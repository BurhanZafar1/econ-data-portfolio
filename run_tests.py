"""Run every test suite in the repository and print one line for each.

Each project keeps its own tests and its own `pytest.ini`, so a plain `pytest`
at the root of the repository does not run them. This script finds every
folder that has a `tests` folder (the root, `shared/` and each folder under
`projects/`), runs `pytest` inside it as a separate process, and prints one
line per folder with the counts, the time taken and a status.

Usage:

    python run_tests.py                 # every suite
    python run_tests.py --skip 08       # leave out folders whose name contains 08
    python run_tests.py --only 14 15    # only folders whose name contains 14 or 15
    python run_tests.py --list          # print the suites and stop

The exit code is 0 when every suite that ran has status ok, and 1 otherwise.

Two limits. The suites run with the Python that runs this script, so the
packages in every project's `requirements.txt` have to be installed in it; the
script does not build one environment per project. And the status column also
reports `changed files` when a suite passes but leaves tracked files modified
or new untracked files behind in its folder (checked with `git status`), since
a test that rewrites committed output is a defect even when it passes. That
check is skipped when git is not available.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# The words pytest uses in its last line, mapped to the four counts kept here.
_COUNT_WORDS = {
    "passed": "passed",
    "failed": "failed",
    "skipped": "skipped",
    "error": "errors",
    "errors": "errors",
    "xfailed": "skipped",
    "xpassed": "passed",
}
_COUNT_RE = re.compile(r"(\d+) (passed|failed|skipped|errors?|xfailed|xpassed)\b")


@dataclass
class SuiteResult:
    name: str
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: int = 0
    seconds: float = 0.0
    returncode: int = 0
    changed: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        if self.returncode == 5:
            return "no tests"
        if self.returncode != 0 or self.failed or self.errors:
            return "FAILED"
        if self.changed:
            return "changed files"
        return "ok"

    @property
    def ok(self) -> bool:
        return self.status == "ok"


def find_suites(root: Path) -> list[Path]:
    """Folders with a `tests` folder: the root, `shared`, then each project in name order."""
    candidates = [root, root / "shared"]
    projects = root / "projects"
    if projects.is_dir():
        candidates += sorted(p for p in projects.iterdir() if p.is_dir())
    return [p for p in candidates if (p / "tests").is_dir()]


def suite_name(path: Path, root: Path) -> str:
    return "." if path == root else path.relative_to(root).as_posix()


def select(names: list[str], only: list[str], skip: list[str]) -> list[str]:
    """Keep names that contain any `only` text (all if empty) and none of the `skip` texts."""
    kept = [n for n in names if not only or any(o in n for o in only)]
    return [n for n in kept if not any(s in n for s in skip)]


def parse_summary(output: str) -> dict[str, int]:
    """Read the counts from the last line of pytest output that has any.

    `pytest -q` ends with a line such as `25 passed, 6 skipped in 2.42s`.
    Returns the four counts, all zero when no such line is found.
    """
    counts = {"passed": 0, "failed": 0, "skipped": 0, "errors": 0}
    for line in reversed(output.splitlines()):
        found = _COUNT_RE.findall(line)
        if found:
            for number, word in found:
                counts[_COUNT_WORDS[word]] += int(number)
            break
    return counts


def changed_files(path: Path) -> list[str] | None:
    """Lines of `git status --porcelain` for a folder, or None when git cannot be used."""
    try:
        done = subprocess.run(
            ["git", "status", "--porcelain", "--", "."],
            cwd=path, capture_output=True, text=True, check=False,
        )
    except OSError:
        return None
    if done.returncode != 0:
        return None
    return [line for line in done.stdout.splitlines() if line.strip()]


def run_suite(path: Path, root: Path, timeout: float) -> tuple[SuiteResult, str]:
    """Run pytest in one folder. Returns the result and the full pytest output."""
    name = suite_name(path, root)
    before = changed_files(path)
    start = time.monotonic()
    try:
        done = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
            cwd=path, capture_output=True, text=True, timeout=timeout, check=False,
        )
        output, returncode = done.stdout + done.stderr, done.returncode
    except subprocess.TimeoutExpired as exc:
        partial = exc.stdout or ""
        if isinstance(partial, bytes):
            partial = partial.decode(errors="replace")
        output, returncode = partial + f"\nstopped after {timeout:.0f} seconds\n", 124
    seconds = time.monotonic() - start
    result = SuiteResult(name=name, seconds=seconds, returncode=returncode, **parse_summary(output))
    after = changed_files(path)
    if before is not None and after is not None:
        result.changed = [line for line in after if line not in before]
    return result, output


def format_line(result: SuiteResult, width: int) -> str:
    return (
        f"{result.name:<{width}}  {result.passed:>4} passed  {result.failed:>3} failed  "
        f"{result.skipped:>3} skipped  {result.errors:>3} errors  {result.seconds:>6.1f}s  {result.status}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run every test suite and print one line for each.")
    parser.add_argument("--only", nargs="+", default=[], metavar="TEXT",
                        help="run only folders whose name contains one of these texts")
    parser.add_argument("--skip", nargs="+", default=[], metavar="TEXT",
                        help="leave out folders whose name contains one of these texts")
    parser.add_argument("--timeout", type=float, default=1800.0,
                        help="seconds allowed for one suite (default 1800)")
    parser.add_argument("--list", action="store_true", help="print the suites and stop")
    parser.add_argument("--verbose", action="store_true",
                        help="print the full pytest output of every suite, not only the ones that fail")
    args = parser.parse_args(argv)

    paths = {suite_name(p, ROOT): p for p in find_suites(ROOT)}
    names = select(list(paths), args.only, args.skip)
    if args.list:
        print("\n".join(names))
        return 0
    if not names:
        print("no suite matches")
        return 1

    width = max(len(n) for n in names)
    results = []
    for name in names:
        result, output = run_suite(paths[name], ROOT, args.timeout)
        results.append(result)
        print(format_line(result, width), flush=True)
        if args.verbose or result.status == "FAILED":
            print(output.rstrip())
        for line in result.changed:
            print(f"    {line}")

    total = SuiteResult(
        name=f"{len(results)} suites",
        passed=sum(r.passed for r in results), failed=sum(r.failed for r in results),
        skipped=sum(r.skipped for r in results), errors=sum(r.errors for r in results),
        seconds=sum(r.seconds for r in results),
        returncode=0 if all(r.ok for r in results) else 1,
    )
    line = format_line(total, width)
    if not all(r.ok for r in results):
        line = line[: line.rindex("FAILED")] + "not all ok"
    print("-" * len(line))
    print(line)
    return total.returncode


if __name__ == "__main__":
    sys.exit(main())
