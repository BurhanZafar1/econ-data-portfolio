# Shared module: probabilistic and deflated Sharpe ratios

One tested copy of the Sharpe ratio statistics that the backtest projects use. Projects 10 (pairs trading) and 12 (time series momentum) each carried their own copy of the same formulas; both now import this one.

## The problem

A backtest that reports the best of many tried variants overstates what the strategy earns. If 50 strategies with no true return are each run on 20 years of monthly data, the best of them looks significant in a plain test most of the time. The deflated Sharpe ratio asks a harder question: is the reported ratio above what the best of that many useless trials would be expected to show, after allowing for the length of the sample and for skewed or fat tailed returns?

## What is in it

`backtest_stats/sharpe.py`:

| Function | What it returns |
|---|---|
| `sharpe_ratio(x)` | Mean over sample standard deviation of a return series, per period |
| `sharpe_ratio_se(sr, n, skew, kurt)` | Standard error of that ratio, allowing for skewness and kurtosis (Mertens, 2002) |
| `probabilistic_sharpe(sr, sr_star, n, skew, kurt)` | Probability that the true ratio is above `sr_star` |
| `min_track_record_length(sr, sr_star, skew, kurt, confidence)` | Number of returns needed for that probability to reach the confidence level |
| `expected_max_sharpe(var_sr, n_trials)` | Expected best ratio among `n_trials` trials that all have a true ratio of zero |
| `deflated_sharpe(x, trial_srs, n_trials)` | The probabilistic ratio measured against that expected best, and the expected best itself |

Every ratio is per period (per month for monthly returns), not annualized. Kurtosis is raw, so a normal distribution has 3.

## Checks

```bash
cd shared
pip install -r requirements.txt
pytest               # 15 tests, about 1 second
```

**Against the paper.** Bailey and Lopez de Prado (2014) work one example: 100 trials, a variance of 1/2 across the annualized trial ratios, five years of daily returns (1,250), an annualized ratio of 2.5, skewness of -3 and kurtosis of 10. The tests reproduce its numbers:

| Quantity | Paper | This module |
|---|---|---|
| Expected best of 100 trials, daily | 0.1132 | 0.1132 |
| The same, annualized | 1.79 | 1.79 |
| Deflated Sharpe ratio at 100 trials | 0.9004 | 0.9004 |
| Deflated Sharpe ratio at 46 trials | 0.9505 | 0.9505 |
| Most trials at which normal returns would still pass 0.95 | 88 | 88 |

The paper's numbers were checked against a published walk through of the example ([interactiveml.org](https://interactiveml.org/blog/deflated-sharpe-ratio), read 2026-12-23) because the journal text was not reachable from the automated environment that day. They are computed results from stated inputs, so the match is a check of the formulas, not of any data.

**Against simulation.** These use simulated returns only, with fixed seeds.

* The expected best of 10, 50 and 200 normal draws with standard deviation 0.1 is 0.157, 0.228 and 0.277 by the formula and 0.154, 0.225 and 0.275 in 40,000 simulated sets. The formula is an approximation and sits about 0.003 high in each case.
* For returns with skewness -2 and kurtosis 9 and a true ratio of 0.3 over 240 periods, the standard deviation of the estimated ratio across 20,000 simulated samples is 0.0870. The formula gives 0.0863. The formula that assumes normal returns gives 0.0661, which is 23 percent too small.
* In 200 simulated studies, each keeping the best of 50 strategies with no true return over 240 months, a plain test against zero passes the best strategy at the 95 percent level in 91 percent of studies. The deflated ratio passes it in none of the 200.

## Limits

* The standard error assumes returns that are independent over time. Autocorrelation changes the true error, and this module does not correct for it.
* The expected best assumes independent trials. Variants of one strategy are usually correlated, so the count of trials overstates the number of independent tests and the deflated ratio comes out too low. `deflated_sharpe` takes `n_trials` so that a smaller count can be tried, but the module does not estimate that count.
* The last simulation shows the deflated ratio passing in none of 200 studies where a test of exact size would pass in about 5 percent. Measured against the expected best, a useless best strategy sits near the threshold and seldom clears it by 1.645 standard errors. The method is conservative in that setting, and 200 studies cannot say by how much.
* The formulas take per period ratios. Passing annualized ratios with a count of months or days gives a wrong answer without any error.

## Use from a project

Projects 10 and 12 add this folder to the import path at the top of their own `stats.py` and keep the function names they had, so their `run.py` and tests are unchanged. The largest difference between the old copies and this module over 500 random return series was 2.2e-16, and the deflated ratios in `output/headline.json` of both projects agree with the committed ones to 15 significant digits after a full rerun of each (2026-12-23). A project folder copied out of the repository on its own would need this folder beside it.

## References

* Bailey, D. H., and Lopez de Prado, M. (2012). The Sharpe Ratio Efficient Frontier. *Journal of Risk* 15(2), 3 to 44.
* Bailey, D. H., and Lopez de Prado, M. (2014). The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality. *Journal of Portfolio Management* 40(5), 94 to 107. [SSRN 2460551](https://papers.ssrn.com/abstract=2460551).
* Mertens, E. (2002). Comments on variance of the IID estimator in Lo (2002). Working paper.
