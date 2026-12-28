"""Tests for the root level test runner, on text and on small folders made for the test."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import run_tests  # noqa: E402


def test_parse_summary_reads_passed_and_skipped():
    assert run_tests.parse_summary("....\n25 passed, 6 skipped in 2.42s\n") == {
        "passed": 25, "failed": 0, "skipped": 6, "errors": 0}


def test_parse_summary_reads_failures_and_errors():
    out = "FAILED tests/test_a.py::test_x\n2 failed, 3 passed, 1 error in 0.10s"
    assert run_tests.parse_summary(out) == {"passed": 3, "failed": 2, "skipped": 0, "errors": 1}


def test_parse_summary_uses_the_last_line_with_counts():
    out = "3 passed in a message printed by a test\n1 passed, 2 warnings in 0.01s\n"
    assert run_tests.parse_summary(out)["passed"] == 1


def test_parse_summary_without_a_summary_line_is_all_zero():
    assert run_tests.parse_summary("ImportError: no module named x") == {
        "passed": 0, "failed": 0, "skipped": 0, "errors": 0}


def test_select_only_and_skip():
    names = ["shared", "projects/08-lstm", "projects/14-soy", "projects/15-beef"]
    assert run_tests.select(names, [], []) == names
    assert run_tests.select(names, ["14", "15"], []) == ["projects/14-soy", "projects/15-beef"]
    assert run_tests.select(names, [], ["08"]) == ["shared", "projects/14-soy", "projects/15-beef"]
    assert run_tests.select(names, ["projects"], ["15"]) == ["projects/08-lstm", "projects/14-soy"]


def _make_suite(folder: Path, body: str) -> None:
    (folder / "tests").mkdir(parents=True)
    (folder / "pytest.ini").write_text("[pytest]\ntestpaths = tests\n")
    (folder / "tests" / "test_it.py").write_text(body)


def test_find_suites_keeps_only_folders_with_tests(tmp_path):
    _make_suite(tmp_path / "projects" / "02-b", "def test_a():\n    assert True\n")
    _make_suite(tmp_path / "projects" / "01-a", "def test_a():\n    assert True\n")
    (tmp_path / "projects" / "03-no-tests").mkdir()
    _make_suite(tmp_path / "shared", "def test_a():\n    assert True\n")
    found = [run_tests.suite_name(p, tmp_path) for p in run_tests.find_suites(tmp_path)]
    assert found == ["shared", "projects/01-a", "projects/02-b"]


def test_run_suite_counts_a_passing_and_a_failing_folder(tmp_path):
    _make_suite(tmp_path / "good", "import pytest\n\ndef test_a():\n    assert True\n\n"
                                   "@pytest.mark.skip(reason='x')\ndef test_b():\n    assert False\n")
    _make_suite(tmp_path / "bad", "def test_a():\n    assert 1 == 2\n\ndef test_b():\n    assert True\n")
    good, _ = run_tests.run_suite(tmp_path / "good", tmp_path, timeout=120)
    bad, output = run_tests.run_suite(tmp_path / "bad", tmp_path, timeout=120)
    assert (good.passed, good.failed, good.skipped, good.status) == (1, 0, 1, "ok")
    assert (bad.passed, bad.failed, bad.status) == (1, 1, "FAILED")
    assert "assert 1 == 2" in output


def test_run_suite_reports_a_folder_whose_tests_cannot_be_imported(tmp_path):
    _make_suite(tmp_path / "broken", "import a_module_that_does_not_exist\n")
    result, _ = run_tests.run_suite(tmp_path / "broken", tmp_path, timeout=120)
    assert result.errors == 1
    assert result.status == "FAILED"


def test_run_suite_flags_a_passing_test_that_leaves_a_file_behind(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    _make_suite(tmp_path / "writer", "from pathlib import Path\n\ndef test_a():\n"
                                     "    Path('left_behind.txt').write_text('x')\n")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    result, _ = run_tests.run_suite(tmp_path / "writer", tmp_path, timeout=120)
    assert result.passed == 1
    assert result.status == "changed files"
    assert any("left_behind.txt" in line for line in result.changed)
    assert not result.ok
