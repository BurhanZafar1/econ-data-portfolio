# 18 · Volatility managed portfolios: replicating Moreira and Muir (2017), Table I

## The problem

Moreira and Muir (2017) report that an investor who holds less of a risk factor after a volatile month and more after a calm one earns a higher return for the same risk than one who holds a fixed amount. The claim is surprising because the standard view is that risk and expected return move together, so cutting risk should cut return in proportion.

This folder is step one: rebuild the first panel of their first table from public data, with tests, and say how close the rebuilt numbers are to the published ones. It makes no claim yet about whether the strategy can be run in practice or whether it has worked since the paper's sample ended. Those are the next steps on the roadmap.

## Why it matters

Scaling a position by recent volatility is used across asset management, in risk parity funds, trend following funds and volatility targeting overlays. The paper is the standard academic reference for it. Before testing a result outside its sample, it has to be reproduced inside it, so that any later difference comes from the new data and not from a mistake in the code.

## Data

Kenneth R. French Data Library, `https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html`, retrieved 2026-12-28 by `get_data.py`. Six files, the monthly and the daily version of each: Fama/French 3 Factors, Momentum Factor (Mom), and Fama/French 5 Factors (2x3). All six say they were built from the 2026-10 CRSP database. Copyright Eugene F. Fama and Kenneth R. French.

The factors are monthly returns in percent on long and short stock portfolios: the market less the Treasury bill rate (Mkt-RF), small less big companies (SMB), high less low book to market (HML), past winners less past losers (Mom), high less low profitability (RMW) and low less high investment (CMA). Mkt-RF, SMB and HML start in 1926-07, Mom in 1927-01 monthly and 1926-11 daily, RMW and CMA in 1963-07.

`data/raw/` holds the two tidy files the code reads and `SOURCES.json`, which records the URL, the retrieval date, the first line of each downloaded file and a SHA256 checksum of each download. `run.py` reads the committed files and does not download.

## Method

For each factor:

1. Realized variance of a month is the sum of the squared deviations of that month's daily returns from their mean for the month.
2. The managed return in month t is the factor's return in month t times c divided by the realized variance of month t-1. The weight is known before the month starts.
3. The constant c is set so that the managed return has the same standard deviation as the original factor over the whole sample. It changes the scale of the managed return and nothing else.
4. Regress the managed return on the original factor with a constant. Both are multiplied by 12 first, as in the paper, so the constant (the alpha) is in percent a year. Standard errors are heteroskedasticity robust (HC1).

A positive alpha means the managed factor earned more than its exposure to the original factor explains.

The paper states a sample of 1926 to 2015. Its observation counts (1,065 months for Mkt-RF, SMB and HML, 1,060 for Mom, 621 for RMW and CMA) are met exactly by a sample that ends in 2015-04, so that is the end date used here.

The published values are in `src/volman/paper.py`, read on 2026-12-28 from the published version of the paper on the first author's page (`https://amoreira2.github.io/alan-moreira.github.io/VolPortfolios_published.pdf`). The paper's table has ten factors; the four that the French library does not provide (currency carry, ROE, IA and betting against beta) are not rebuilt.

## Result

Alpha and RMSE in percent a year, sample ending 2015-04. Produced by `run.py`; the full table is in `output/table1_replication.csv`.

| Factor | Months | Alpha | Paper | Standard error | Paper | Beta | Paper | R squared | Paper | RMSE | Paper |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mkt-RF | 1065 | 4.93 | 4.86 | 1.57 | 1.56 | 0.60 | 0.61 | 0.36 | 0.37 | 51.79 | 51.39 |
| SMB | 1065 | -0.59 | -0.58 | 0.91 | 0.91 | 0.61 | 0.62 | 0.37 | 0.38 | 30.55 | 30.44 |
| HML | 1065 | 1.72 | 1.97 | 1.05 | 1.02 | 0.54 | 0.57 | 0.29 | 0.32 | 35.68 | 34.92 |
| Mom | 1060 | 12.83 | 12.51 | 1.72 | 1.71 | 0.45 | 0.47 | 0.20 | 0.22 | 51.08 | 50.37 |
| RMW | 621 | 2.80 | 2.44 | 0.89 | 0.83 | 0.58 | 0.62 | 0.34 | 0.38 | 21.84 | 20.16 |
| CMA | 621 | 0.36 | 0.38 | 0.68 | 0.67 | 0.67 | 0.68 | 0.45 | 0.46 | 17.64 | 17.55 |

![Alphas beside the published ones](output/fig1_alpha_replication.png)

What the table shows:

* The number of months matches the paper for all six factors.
* Every alpha is within 0.37 of a percentage point of the published one, which is less than half of the published standard error for each factor. The largest gaps are RMW (2.80 against 2.44), Mom (12.83 against 12.51) and HML (1.72 against 1.97). Mkt-RF, SMB and CMA are within 0.08.
* The conclusions agree. The alpha is more than two standard errors above zero for the market, momentum and profitability, and cannot be told apart from zero for size and investment. Value sits just under two standard errors in the paper (1.97 over 1.02) and at 1.6 here.
* Annualized Sharpe ratios of the original and the managed factor over the same months: market 0.42 and 0.52, momentum 0.48 and 0.99, profitability 0.41 and 0.60. For the other three the managed version has the lower ratio: size 0.23 and 0.08, value 0.39 and 0.35, investment 0.54 and 0.41. A positive alpha with a lower Sharpe ratio, as for value, means the gain would come only from holding the managed and the original factor together.

The match is not exact and the reason is not established. French rebuilds the factor history when CRSP is updated and when the construction changes, and the files used here are from 2026-10 while the paper used files from about 2015. That would explain small gaps, but the 2015 files were not available to check it. One choice in the method was checked: if realized variance is the average of the squared deviations and not their sum, which differs only because months have different numbers of trading days, the alphas become 4.85, -0.48, 1.77, 12.44, 2.88 and 0.33 (`output/alpha_by_variance_definition.csv`). That moves the market and momentum closer to the paper and size and profitability further away, so it does not account for the gaps either.

## Limits

* This is an in sample result on the paper's own period. Nothing here is out of sample.
* The constant c uses the standard deviation over the whole sample, which no investor knew in advance. It does not change the Sharpe ratio or the t statistic of the alpha, but the size of the alpha in percent depends on it.
* The weights are large at times. For the market the median weight is 0.94 and 8 percent of months have a weight above 3; the largest is 16.8 in 1964-03, after a February in which the daily market return had a standard deviation of 0.18 percent. For momentum 16 percent of months are above 3 and the largest weight is 20.5. No limit on leverage is applied.
* No trading costs. The factors are themselves long and short portfolios that are costly to trade, and the managed version changes its position every month.
* A positive alpha says that some mix of the managed and the original factor beat the original alone over the sample. The mix that does so is known only afterwards. Cederburg, O'Doherty, Wang and Yan (2020, Journal of Financial Economics) examine whether an investor could have captured the gain in real time; that check is not done here.
* Six of the paper's ten factors are covered.

## Run

```bash
pip install -r requirements.txt
python run.py          # tables and chart from the committed files
python -m pytest       # 20 tests, about 25 seconds
python get_data.py     # optional: download the files again; history can be revised
```

## Tests

* `tests/test_french.py`: the parser reads the monthly block and not the annual one, turns the missing code into a blank, and reads daily dates.
* `tests/test_managed.py`: realized variance, the managed return and the regression worked by hand on three or four numbers; the weight for a month does not change when later data change; on simulated returns with constant volatility the mean alpha over 60 samples is near zero, and with persistent volatility and a constant mean return it is positive.
* `tests/test_replication.py`: the committed files give the paper's observation counts exactly and alphas within 0.4 of the published ones, and the committed output table is what the code produces.

## Reference

Moreira, A., and Muir, T. (2017). Volatility-Managed Portfolios. Journal of Finance 72(4), 1611 to 1644.
