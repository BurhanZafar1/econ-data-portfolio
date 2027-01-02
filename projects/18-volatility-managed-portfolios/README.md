# 18 · Volatility managed portfolios: replicating Moreira and Muir (2017), Table I, and the years since

## The problem

Moreira and Muir (2017) report that an investor who holds less of a risk factor after a volatile month and more after a calm one earns a higher return for the same risk than one who holds a fixed amount. The claim is surprising because the standard view is that risk and expected return move together, so cutting risk should cut return in proportion.

This folder does two things. It rebuilds the first panel of their first table from public data, with tests, and says how close the rebuilt numbers are to the published ones. It then repeats the regression on the 138 months after the paper's sample ended, 2015-05 to 2026-10, which the authors could not have seen, first with the size of the position fixed in 2015, then with it reset each January from earlier data, then with it set by a variance or a volatility target, and last with a cap on the weight. It makes no claim yet about whether the strategy can be run in practice; that is the next step on the roadmap.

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

## After the paper's sample: 2015-05 to 2026-10

The paper's sample ends in 2015-04. The French files run to 2026-10, which leaves 138 months the authors did not have. For each factor the constant c is kept at the value set on the paper's sample, so the managed return in each later month uses only the realized variance of the month before and a number fixed in 2015. The regression is then run on the 138 months alone. The code is `src/volman/oos.py` and the full table is `output/table2_out_of_sample.csv`.

Alpha in percent a year, with a 95 percent interval from robust standard errors:

| Factor | Months | Alpha | 95 percent interval | t | t expected | Gap | Appraisal ratio | In sample | Sharpe, original | Sharpe, managed |
|---|---|---|---|---|---|---|---|---|---|---|
| Mkt-RF | 138 | 1.17 | -6.98 to 9.33 | 0.28 | 1.13 | -0.80 | 0.10 | 0.33 | 0.76 | 0.54 |
| SMB | 138 | -0.76 | -2.34 to 0.82 | -0.95 | -0.23 | -0.67 | -0.28 | -0.07 | -0.22 | -0.34 |
| HML | 138 | -1.52 | -3.40 to 0.36 | -1.58 | 0.59 | -2.04 | -0.47 | 0.17 | 0.01 | -0.30 |
| Mom | 138 | 1.38 | -1.13 to 3.89 | 1.07 | 2.69 | -1.52 | 0.31 | 0.87 | 0.19 | 0.35 |
| RMW | 138 | 0.61 | -0.38 to 1.60 | 1.21 | 1.48 | -0.24 | 0.34 | 0.44 | 0.20 | 0.39 |
| CMA | 138 | -1.15 | -2.78 to 0.49 | -1.38 | 0.25 | -1.47 | -0.41 | 0.07 | 0.01 | -0.27 |

![The t statistic after 2015-04 beside the one expected](output/fig2_out_of_sample_t.png)

How to read the columns:

* The alpha in percent depends on the size of the position, and with c fixed the positions were small. The median monthly realized variance of the five long and short factors was 2.3 to 4.0 times as large after 2015-04 as over the long sample that set c (1.3 times for the market), so their median weight fell from between 0.73 and 1.09 to between 0.25 and 0.34, and their managed versions ran at 28 to 51 percent of the factor's own standard deviation. For the market the median weight was 0.71 and the two standard deviations were about equal (4.40 and 4.48 percent a month). An alpha of 1.38 for momentum after 2015 is therefore not on the same scale as 12.83 before.
* The appraisal ratio is the alpha divided by the standard deviation of the regression residual, both annual. It does not depend on c, so it can be compared across the two periods. The column "In sample" is the same ratio up to 2015-04.
* "t expected" is the t statistic that 138 months would be expected to give if the appraisal ratio up to 2015-04 had continued: the in sample t times the square root of 138 over the in sample number of months. "Gap" is the observed t less the expected one, divided by the square root of one plus that ratio of months, so it is in standard errors.

What the table shows:

* No alpha after 2015-04 can be told apart from zero. The largest t statistic is 1.21 (profitability) and the most negative is -1.58 (value).
* The sample is too short to settle the market result in either direction. Had the in sample effect continued unchanged, the expected t for the market would have been 1.13, well short of 2. The observed 0.28 is 0.8 of a standard error below that. The interval for the market alpha runs from -6.98 to 9.33 and contains both zero and the paper's 4.86.
* Momentum is the one factor where 138 months could have confirmed the result: the expected t was 2.69 and the observed one is 1.07, a gap of 1.5 standard errors. The appraisal ratio fell from 0.87 to 0.31. That is weaker than before but not clearly different from it.
* Every factor came in below what its in sample effect implies. Value is the furthest, at 2.0 standard errors, with an appraisal ratio of -0.47 against 0.17 before. The six factors are correlated and share the same months, so this is not six separate pieces of evidence.
* Sharpe ratios over the 138 months: for the market the managed version had the lower one, 0.54 against 0.76, in a period when the market earned 11.9 percent a year over bills. For momentum and profitability the managed version had the higher one, 0.35 against 0.19 and 0.39 against 0.20. For size, value and investment both are near zero or negative and the managed one is lower.

A check on the gap itself: in `tests/test_oos.py`, 120 samples are simulated in which the effect is the same before and after the cut. The gap there has a standard deviation of 1.03, as assumed, but averages -0.23 and not zero. So small negative gaps are partly a property of the measure, and the 2.0 for value is weaker evidence than it looks.

In short, the months since the paper do not confirm the result and do not overturn it. The managed market factor did not beat the market after 2015, but eleven and a half years is too few to say the published alpha has gone.

## Resetting c each January

The table above keeps c at its 2015 value, and under that rule the five long and short factors ran at 28 to 51 percent of the factor's own risk. An earlier version of this README said that an investor who reset c each year from past data would have held larger positions. That was a guess, and this section checks it. The answer depends on how much of the past the reset uses.

Two rules are compared with the fixed one. Under both, the constant for a year is set in January from months that end the December before, so nothing from the year itself is used (`yearly_c` and `managed_returns_reset` in `src/volman/oos.py`).

1. All earlier months. The constant is the one a run ending the previous December would have set.
2. The last 240 months. The same calculation on the twenty years before January only.

"Risk against the factor" is the standard deviation of the managed return over that of the original factor across the 138 months. A value of 1 is what c is meant to deliver. Alpha is in percent a year. The full table is `output/table3_reset_c.csv`.

| Factor | Rule for c | c, 2015 | c, 2026 | Risk against the factor | Median weight | Largest weight | Alpha | 95 percent interval | t | Appraisal ratio |
|---|---|---|---|---|---|---|---|---|---|---|
| Mkt-RF | Fixed in 2015-04 | 9.27 | 9.27 | 0.98 | 0.71 | 4.27 | 1.17 | -6.98 to 9.33 | 0.28 | 0.10 |
| Mkt-RF | Reset, all earlier months | 9.26 | 9.27 | 0.98 | 0.71 | 4.28 | 1.22 | -6.89 to 9.34 | 0.30 | 0.10 |
| Mkt-RF | Reset, last 240 months | 13.03 | 11.13 | 1.49 | 0.88 | 7.59 | 3.01 | -9.91 to 15.92 | 0.46 | 0.15 |
| SMB | Fixed in 2015-04 | 2.16 | 2.16 | 0.51 | 0.32 | 1.22 | -0.76 | -2.34 to 0.82 | -0.95 | -0.28 |
| SMB | Reset, all earlier months | 2.16 | 2.23 | 0.51 | 0.33 | 1.23 | -0.78 | -2.36 to 0.81 | -0.96 | -0.28 |
| SMB | Reset, last 240 months | 5.15 | 3.95 | 1.14 | 0.60 | 2.91 | -1.43 | -5.30 to 2.44 | -0.72 | -0.21 |
| HML | Fixed in 2015-04 | 2.58 | 2.58 | 0.39 | 0.28 | 2.19 | -1.52 | -3.40 to 0.36 | -1.58 | -0.47 |
| HML | Reset, all earlier months | 2.58 | 2.73 | 0.39 | 0.29 | 2.19 | -1.51 | -3.40 to 0.37 | -1.58 | -0.46 |
| HML | Reset, last 240 months | 2.43 | 2.85 | 0.37 | 0.28 | 2.06 | -1.47 | -3.28 to 0.34 | -1.59 | -0.47 |
| Mom | Fixed in 2015-04 | 3.75 | 3.75 | 0.42 | 0.25 | 1.70 | 1.38 | -1.13 to 3.89 | 1.07 | 0.31 |
| Mom | Reset, all earlier months | 3.75 | 3.86 | 0.42 | 0.25 | 1.71 | 1.38 | -1.13 to 3.90 | 1.08 | 0.31 |
| Mom | Reset, last 240 months | 6.89 | 8.28 | 0.86 | 0.50 | 3.27 | 2.67 | -2.46 to 7.80 | 1.02 | 0.30 |
| RMW | Fixed in 2015-04 | 1.23 | 1.23 | 0.28 | 0.27 | 2.61 | 0.61 | -0.38 to 1.60 | 1.21 | 0.34 |
| RMW | Reset, all earlier months | 1.23 | 1.33 | 0.29 | 0.28 | 2.61 | 0.60 | -0.39 to 1.60 | 1.19 | 0.34 |
| RMW | Reset, last 240 months | 2.89 | 2.24 | 0.66 | 0.54 | 6.11 | 1.40 | -1.14 to 3.94 | 1.08 | 0.31 |
| CMA | Fixed in 2015-04 | 1.26 | 1.26 | 0.47 | 0.34 | 2.66 | -1.15 | -2.78 to 0.49 | -1.38 | -0.41 |
| CMA | Reset, all earlier months | 1.26 | 1.38 | 0.48 | 0.35 | 2.68 | -1.18 | -2.82 to 0.46 | -1.41 | -0.42 |
| CMA | Reset, last 240 months | 2.01 | 1.83 | 0.70 | 0.48 | 4.05 | -1.79 | -4.35 to 0.77 | -1.37 | -0.40 |

![Risk of the managed factor against the original under each rule](output/fig3_risk_by_rule.png)

What the table shows:

* Resetting c from all earlier months changes almost nothing. Over the eleven resets the constant moves by at most 10 percent (investment, 1.26 to 1.38) and by under 0.1 percent for the market. Eleven more years added to a history of 52 or 89 years barely move the two standard deviations that set it. Risk against the factor moves by at most 0.01, the five long and short factors stay at 0.29 to 0.51, and no alpha moves by more than 0.06 of a point.
* So the small positions after 2015 do not come from fixing c in 2015. They come from setting c on the whole history. The standard deviation of the factor return over last month's variance was 1.7 to 3.0 times as large up to 2015-04 as after it for the five long and short factors (1.2 times for the market), and about half of its sum of squares up to 2015-04 sits in 5 percent of the months, those that followed an unusually calm month. A constant sized to that history is too small for a period without such months.
* The 240 month window gives larger positions for five of the six factors. Its constant in 2015 is 1.4 to 2.4 times the fixed one. It does not land on the target either: the managed market factor ran at 1.49 times the market's risk and size at 1.14, while momentum, investment and profitability ran at 0.86, 0.70 and 0.66. For value the window's constant in 2015 is lower than the fixed one and the risk stays at 0.37; the month with the largest return over lagged variance in value's whole history up to 2015-04, 2007-07, is inside that window.
* The alphas in percent scale with the positions, as expected. Momentum goes from 1.38 to 2.67 and the market from 1.17 to 3.01 under the window, and the intervals widen as well (the market's is -9.91 to 15.92 against -6.98 to 9.33).
* The evidence does not change. Under all three rules every alpha keeps its sign and no t statistic reaches 2. The t statistics move by at most 0.04 with the first rule and 0.24 with the window, and the appraisal ratios by at most 0.02 and 0.07. They move at all because a constant that changes between years is no longer a pure change of scale.
* The window also brings back large weights. The market's largest weight is 7.6 against 4.3 with c fixed, and profitability's is 6.1 against 2.6.

Limits of this check: 240 months is one choice of window and was not tuned. With 120 months, which is not in the table, the positions are larger than the fixed ones for all six factors, with risk against the factor between 0.44 and 1.36, and still no t statistic reaches 2; the one for profitability falls from 1.21 to 0.44, so a short window is not a pure change of scale. No rule here caps the weight or charges trading costs. The check says how large the positions would have been, not whether the strategy was worth running.

## Sizing the position by a target in place of c

Both rules for c above set the size of the position from the ratio of two standard deviations over a stretch of the past. This section tries the more direct rule that a volatility targeting overlay uses: hold one unit of the factor when last month was as volatile as the factor's own history, more when it was calmer and less when it was rougher.

First, what the two papers say about this choice. Moreira and Muir choose c so that the managed and the original factor have the same standard deviation over the whole sample, and note that c has no effect on the Sharpe ratio, so using the whole sample for it does not drive their result. As a robustness check they also scale by realized volatility in place of realized variance, which they report makes the weights much less extreme while keeping about the same Sharpe ratio, and they cap leverage at 1 and at 1.5. Cederburg, O'Doherty, Wang and Yan (2020) point out that the whole sample constant is not known to an investor in real time. Their real time investor uses, each month, the constant that equates the two variances over the training period before that month, which is the rule of the section above, and their base case limits the total position to 5. Neither paper sets the weight from a target level of variance, so the two rules below are this project's own and are not a replication of either. These points were read on 2026-12-31 from the NBER working paper version of Moreira and Muir (`https://www.nber.org/papers/w22208.pdf`) and from a copy of Cederburg and others on a coauthor's page (`https://www.lehigh.edu/~xuy219/research/COWY.pdf`); the published versions may word them differently.

The two rules (`src/volman/target.py`):

1. Variance target. The weight is the factor's historical variance over last month's realized variance. This is the paper's rule with c replaced by the variance of the factor's monthly returns.
2. Volatility target. The weight is the square root of that ratio: the factor's historical standard deviation over last month's realized volatility.

The historical variance for a year is taken in January from the monthly returns up to the December before, from all of them or from the last 240. Nothing from the year itself is used.

"Target" is the historical standard deviation in percent a month, in the first and the last year. "Risk against the factor" is as in the section above. The full table is `output/table4_target.csv`.

| Factor | Rule | Target, percent a month, 2015 | 2026 | Risk against the factor | Mean weight | Median weight | Largest weight | Alpha | 95 percent interval | t | Appraisal ratio | Sharpe, original | Sharpe, managed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mkt-RF | Variance target, all earlier months | 5.40 | 5.31 | 3.02 | 3.01 | 2.17 | 13.28 | 3.80 | -21.32 to 28.91 | 0.30 | 0.10 | 0.76 | 0.54 |
| Mkt-RF | Variance target, last 240 months | 4.50 | 4.50 | 2.10 | 2.11 | 1.51 | 9.57 | 3.26 | -14.15 to 20.68 | 0.37 | 0.12 | 0.76 | 0.56 |
| Mkt-RF | Volatility target, all earlier months | 5.40 | 5.31 | 1.36 | 1.58 | 1.47 | 3.64 | 1.23 | -5.61 to 8.06 | 0.35 | 0.11 | 0.76 | 0.71 |
| Mkt-RF | Volatility target, last 240 months | 4.50 | 4.50 | 1.13 | 1.32 | 1.23 | 3.09 | 1.19 | -4.51 to 6.90 | 0.41 | 0.13 | 0.76 | 0.72 |
| SMB | Variance target, all earlier months | 3.20 | 3.15 | 2.37 | 1.80 | 1.50 | 5.71 | -3.53 | -10.95 to 3.90 | -0.93 | -0.27 | -0.22 | -0.34 |
| SMB | Variance target, last 240 months | 3.44 | 2.51 | 2.47 | 1.69 | 1.09 | 6.31 | -2.51 | -11.57 to 6.54 | -0.54 | -0.16 | -0.22 | -0.27 |
| SMB | Volatility target, all earlier months | 3.20 | 3.15 | 1.39 | 1.28 | 1.22 | 2.39 | -1.12 | -3.69 to 1.44 | -0.86 | -0.25 | -0.22 | -0.29 |
| SMB | Volatility target, last 240 months | 3.44 | 2.51 | 1.35 | 1.20 | 1.04 | 2.51 | -0.73 | -3.87 to 2.41 | -0.45 | -0.13 | -0.22 | -0.26 |
| HML | Variance target, all earlier months | 3.53 | 3.56 | 1.85 | 1.80 | 1.37 | 10.59 | -7.18 | -16.19 to 1.83 | -1.56 | -0.46 | 0.01 | -0.30 |
| HML | Variance target, last 240 months | 3.12 | 3.26 | 1.45 | 1.42 | 1.07 | 8.24 | -5.96 | -13.21 to 1.29 | -1.61 | -0.47 | 0.01 | -0.32 |
| HML | Volatility target, all earlier months | 3.53 | 3.56 | 1.18 | 1.23 | 1.17 | 3.25 | -2.22 | -5.61 to 1.17 | -1.28 | -0.38 | 0.01 | -0.14 |
| HML | Volatility target, last 240 months | 3.12 | 3.26 | 1.03 | 1.09 | 1.04 | 2.87 | -2.20 | -5.35 to 0.94 | -1.37 | -0.40 | 0.01 | -0.16 |
| Mom | Variance target, all earlier months | 4.77 | 4.68 | 2.52 | 2.13 | 1.49 | 10.26 | 8.29 | -6.81 to 23.39 | 1.08 | 0.31 | 0.19 | 0.35 |
| Mom | Variance target, last 240 months | 5.29 | 4.44 | 3.12 | 2.50 | 1.58 | 13.39 | 9.64 | -9.87 to 29.16 | 0.97 | 0.28 | 0.19 | 0.33 |
| Mom | Volatility target, all earlier months | 4.77 | 4.68 | 1.30 | 1.33 | 1.22 | 3.20 | 3.20 | -1.70 to 8.10 | 1.28 | 0.37 | 0.19 | 0.34 |
| Mom | Volatility target, last 240 months | 5.29 | 4.44 | 1.41 | 1.41 | 1.26 | 3.66 | 3.44 | -2.32 to 9.20 | 1.17 | 0.34 | 0.19 | 0.33 |
| RMW | Variance target, all earlier months | 2.24 | 2.23 | 1.12 | 1.52 | 1.07 | 10.63 | 2.44 | -1.50 to 6.39 | 1.21 | 0.34 | 0.20 | 0.39 |
| RMW | Variance target, last 240 months | 3.03 | 1.93 | 1.81 | 2.46 | 1.10 | 19.43 | 3.99 | -3.74 to 11.72 | 1.01 | 0.29 | 0.20 | 0.36 |
| RMW | Volatility target, all earlier months | 2.24 | 2.23 | 0.90 | 1.13 | 1.04 | 3.26 | 0.88 | -0.90 to 2.67 | 0.97 | 0.27 | 0.20 | 0.29 |
| RMW | Volatility target, last 240 months | 3.03 | 1.93 | 1.00 | 1.35 | 1.05 | 4.41 | 1.32 | -1.40 to 4.03 | 0.95 | 0.27 | 0.20 | 0.32 |
| CMA | Variance target, all earlier months | 1.99 | 2.07 | 1.48 | 1.53 | 1.08 | 8.17 | -3.71 | -8.77 to 1.34 | -1.44 | -0.42 | 0.01 | -0.28 |
| CMA | Variance target, last 240 months | 2.14 | 1.97 | 1.59 | 1.61 | 1.09 | 9.20 | -4.18 | -10.07 to 1.72 | -1.39 | -0.41 | 0.01 | -0.30 |
| CMA | Volatility target, all earlier months | 1.99 | 2.07 | 1.04 | 1.15 | 1.04 | 2.86 | -1.58 | -3.64 to 0.48 | -1.51 | -0.44 | 0.01 | -0.17 |
| CMA | Volatility target, last 240 months | 2.14 | 1.97 | 1.02 | 1.15 | 1.05 | 3.03 | -1.82 | -4.17 to 0.54 | -1.51 | -0.45 | 0.01 | -0.20 |

![Risk of the managed factor against the original under two rules for c and two targets](output/fig4_risk_by_target.png)

What the table shows:

* The variance target overshoots for every factor. With the history from all earlier months the managed factor ran at 1.12 (profitability) to 3.02 (market) times the factor's own risk, and with 240 months at 1.45 to 3.12. With c fixed the same ratios were 0.28 to 0.98. So the two ways of sizing the same signal from the same past miss in opposite directions.
* The reason is arithmetic, not a change in the market. The average weight is the target times the average of one over last month's variance. The average of one over a number is larger than one over its average when the number varies, and monthly variance varies a great deal: after 2015 the average of the inverse was 1.5 to 2.8 times the inverse of the average. The other piece, the target over the average realized variance after 2015, was between 0.74 and 1.17, so the level of the target was not the problem. The average weights come out at 1.5 to 3.0 and the largest at 5.7 to 13.3. With the 240 month window the largest weight for profitability is 19.4.
* The historical variance is measured on monthly returns and the signal on daily ones, and the two do not agree. Up to 2015-04 the variance of monthly returns was 1.22 (market) to 2.02 (momentum) times the average realized variance, which is what positive correlation between days produces. After 2015 the ratio was 0.67 to 1.21. A variance target built this way inherits that gap; here it happens not to be the main source of the overshoot.
* The volatility target lands much nearer. From all earlier months the managed factor ran at 0.90 to 1.39 times the factor's risk, and from 240 months at 1.00 to 1.41. It is closer to one than the variance target for every factor. Its largest weight is 2.4 to 3.6 (4.4 for profitability with the window), against 5.7 to 13.3. The square root damps both the arithmetic effect above and the swings in the weight.
* It still runs above one for five of the six factors. Part of that is the same arithmetic in a weaker form, and part is that the market, size and momentum factors were less volatile after 2015 than over their history (the market's monthly standard deviation was 4.48 percent against a target of 5.40), so a rule aiming at the historical level holds more than one unit of a calmer factor.
* The evidence does not change. Every alpha has the same sign as with c fixed and no t statistic reaches 2 under any of the four rules; the largest in size is -1.61. The variance target from all earlier months is close to a change of scale of the fixed c rule: its t statistics differ from the fixed ones by at most 0.07. The alphas in percent scale with the position, and so do the intervals. The market's is -21.32 to 28.91.
* The volatility target is a different signal, not a rescaled one, so its t statistics move more, by up to 0.30. Value goes from -1.58 to -1.28 and momentum from 1.07 to 1.28. None of these moves is large against a standard error of about one.
* The managed market factor had the lower Sharpe ratio under all four rules, 0.54 to 0.72 against 0.76 for the market. The volatility target gives up less (0.71 and 0.72) than the variance target (0.54 and 0.56).

A check on simulated data, in `tests/test_target.py`: monthly variance follows a persistent process and the realized variance measures it with a little noise, so there is no gap between daily and monthly variance. The variance target still holds more than 1.5 units on average and runs at more than 1.25 times the factor's risk across 40 samples, and the volatility target runs between 0.9 and 1.25. The overshoot is a property of the rule.

Limits of this check: the target is the factor's own history, which is one choice; a fund would more often pick a fixed number such as 10 percent a year. "Risk against the factor" compares with the factor's risk over 2015-05 to 2026-10, which nobody knew in 2015. No table in this section caps the weight; the next section does. There are no trading costs. Four rules on six correlated factors over 138 months are not 24 separate pieces of evidence.

## A cap on the weight

Every rule above lets the weight go as high as the signal says. The two papers also report results with a limit: Moreira and Muir cap the weight at 1, which means no leverage, and at 1.5, and the base case of Cederburg and others limits the total position to 5 (read on 2026-12-31 from the copies named in the section above). This section applies those three caps to two of the rules above over 2015-05 to 2026-10: c fixed in 2015-04, and the volatility target from all earlier months. In a month whose weight is above the cap the investor holds the cap, and nothing else changes (`src/volman/cap.py`).

A cap is not a change of scale. It removes only the largest positions, the ones taken after the calmest months, so the Sharpe ratio and the t statistic can move.

"Months above" is the share of the 138 months in which the uncapped weight was above the cap. The other columns are as in the tables above, with no cap and with a cap of 1 and of 1.5. The rows for a cap of 5 and the alphas with their intervals are in `output/table5_cap.csv`.

| Factor | Rule | Months above 1, percent | Above 1.5 | Above 5 | Risk against the factor, no cap | Cap 1 | Cap 1.5 | Sharpe, original | Sharpe, managed, no cap | Cap 1 | Cap 1.5 | t, no cap | Cap 1 | Cap 1.5 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mkt-RF | c fixed in 2015-04 | 34 | 19 | 0 | 0.98 | 0.54 | 0.65 | 0.76 | 0.54 | 0.71 | 0.65 | 0.28 | 0.52 | 0.41 |
| Mkt-RF | Volatility target, all earlier months | 74 | 49 | 0 | 1.36 | 0.88 | 1.09 | 0.76 | 0.71 | 0.74 | 0.76 | 0.35 | 0.08 | 0.52 |
| SMB | c fixed in 2015-04 | 2 | 0 | 0 | 0.51 | 0.49 | 0.51 | -0.22 | -0.34 | -0.31 | -0.34 | -0.95 | -0.80 | -0.95 |
| SMB | Volatility target, all earlier months | 73 | 25 | 0 | 1.39 | 0.95 | 1.22 | -0.22 | -0.29 | -0.24 | -0.26 | -0.86 | -0.55 | -0.60 |
| HML | c fixed in 2015-04 | 5 | 1 | 0 | 0.39 | 0.37 | 0.38 | 0.01 | -0.30 | -0.25 | -0.29 | -1.58 | -1.33 | -1.54 |
| HML | Volatility target, all earlier months | 64 | 27 | 0 | 1.18 | 0.88 | 1.08 | 0.01 | -0.14 | -0.01 | -0.08 | -1.28 | -0.30 | -0.91 |
| Mom | c fixed in 2015-04 | 7 | 1 | 0 | 0.42 | 0.38 | 0.42 | 0.19 | 0.35 | 0.36 | 0.36 | 1.07 | 1.12 | 1.09 |
| Mom | Volatility target, all earlier months | 68 | 30 | 0 | 1.30 | 0.88 | 1.08 | 0.19 | 0.34 | 0.26 | 0.34 | 1.28 | 1.17 | 1.68 |
| RMW | c fixed in 2015-04 | 5 | 1 | 0 | 0.28 | 0.27 | 0.28 | 0.20 | 0.39 | 0.34 | 0.37 | 1.21 | 1.00 | 1.15 |
| RMW | Volatility target, all earlier months | 53 | 22 | 0 | 0.90 | 0.78 | 0.87 | 0.20 | 0.29 | 0.23 | 0.27 | 0.97 | 0.43 | 0.77 |
| CMA | c fixed in 2015-04 | 11 | 2 | 0 | 0.47 | 0.41 | 0.46 | 0.01 | -0.27 | -0.28 | -0.30 | -1.38 | -1.54 | -1.52 |
| CMA | Volatility target, all earlier months | 54 | 21 | 0 | 1.04 | 0.84 | 0.97 | 0.01 | -0.17 | -0.09 | -0.13 | -1.51 | -1.34 | -1.36 |

![Share of months in which a cap of 1 or 1.5 binds under the two rules](output/fig5_cap_binding.png)

What the table shows:

* A cap of 5 did nothing after 2015. The largest weight in these months is 4.27 with c fixed and 3.64 with the volatility target, both for the market, so the cap never binds and every number is the same as with no cap. Up to 2015-04, with the constant of the first table, a cap of 5 would have bound in 1 to 5 percent of the months.
* With c fixed, the caps of 1 and 1.5 hardly touch the five long and short factors. Up to 2015-04 a cap of 1 would have bound in 38 to 55 percent of the months and a cap of 1.5 in 25 to 35 percent. After 2015 a cap of 1 binds in 2 to 11 percent of the months and a cap of 1.5 in at most 3 months of 138. The reason is the one found two sections above: the fixed constant gives small positions after 2015. Risk against the factor moves by at most 0.07 and the Sharpe ratio by at most 0.06.
* The market is different. Its fixed c weight was above 1 in 47 months (34 percent) and above 1.5 in 26. Capping at 1 takes the risk from 0.98 of the market's to 0.54 and raises the Sharpe ratio from 0.54 to 0.71; capping at 1.5 gives 0.65. In the 47 months with a weight above 1 the market returned 0.37 percent a month on average against 1.31 percent in the other 91, and those 47 months hold 83 percent of the sum of squares of the uncapped managed return. The largest positions carried most of the risk and earned little, so cutting them helped. That is one period and 47 months, not a rule.
* The volatility target is above 1 most of the time: in 53 to 74 percent of the months. It is above 1.5 in 21 to 49 percent. A cap of 1 therefore turns it into something close to the factor itself, held in full in most months and cut back after a volatile one. The slope on the factor is 0.74 to 0.94, the risk against the factor falls from 0.90 to 1.39 with no cap to 0.78 to 0.95, and the Sharpe ratio moves toward the factor's own for all six. For the two factors where managing helped, that is a loss: momentum goes from 0.34 to 0.26 and profitability from 0.29 to 0.23. For the other four, where managing hurt, it is a smaller loss than before.
* With a cap of 1.5 the volatility target runs at 0.87 to 1.22 times the factor's risk, nearer to one than with no cap for five of the six factors.
* The managed market factor still does not beat the market. Its Sharpe ratio is below the market's 0.76 under five of the six combinations of rule and cap, and level with it, to within 0.001, under the volatility target capped at 1.5. Capping raised it under both rules, which is the opposite of what the paper's argument would lead one to expect: there the gain comes from the large positions after calm months.
* The evidence does not change. Every alpha keeps the sign it has with no cap and no t statistic reaches 2. The largest in size is 1.68, for momentum under the volatility target capped at 1.5, up from 1.28 with no cap, with an interval of -0.41 to 5.48 percent a year. It is the largest of 36 combinations on correlated factors and was not chosen in advance, so it should not be read as a finding about momentum.

Limits of this check: three caps, two rules and one period of 138 months. The cap is on the weight in the factor, and the five long and short factors already hold a dollar long and a dollar short for each unit, so a cap of 1 means no leverage only for the market. There are no trading costs; a cap lowers turnover, which is not measured here. The count of months in which a cap would have bound up to 2015-04 uses the constant of the first table, which is set on that whole sample.

## Limits

* The in sample table is on the paper's own period. The out of sample table uses 138 months, which is short: only an effect as strong as the one for momentum would be expected to show up clearly.
* Keeping c fixed is one honest way to run the strategy after 2015, but it leaves the managed factors at well under the risk of the original ones. Resetting c each January from all earlier data does not change that; a 240 month window does for five factors and overshoots for two (see the section above). Neither changes the t statistics by more than 0.24.
* Sizing by a variance target from the factor's own history overshoots instead, to between 1.1 and 3.0 times the factor's risk. A volatility target lands between 0.9 and 1.4. Neither is a rule from the two papers, and neither moves a t statistic past 2.
* The reading of the gap against 2 assumes the t statistic has a standard error of one and that returns in different months are independent.
* With the weight capped at 1 or 1.5, the fixed c rule is almost unchanged after 2015 for the five long and short factors, the volatility target capped at 1 is close to the factor itself, and a cap of 5 never binds. No t statistic reaches 2 under any cap.
* In the first table the constant c uses the standard deviation over the whole sample, which no investor knew in advance. It does not change the Sharpe ratio or the t statistic of the alpha, but the size of the alpha in percent depends on it.
* The weights are large at times. For the market the median weight is 0.94 and 8 percent of months have a weight above 3; the largest is 16.8 in 1964-03, after a February in which the daily market return had a standard deviation of 0.18 percent. For momentum 16 percent of months are above 3 and the largest weight is 20.5. No limit on leverage is applied in the first four tables.
* No trading costs. The factors are themselves long and short portfolios that are costly to trade, and the managed version changes its position every month.
* A positive in sample alpha says that some mix of the managed and the original factor beat the original alone over the sample. The mix that does so is known only afterwards. Cederburg, O'Doherty, Wang and Yan (2020, Journal of Financial Economics) examine whether an investor could have captured the gain in real time; that check is not done here.
* Six of the paper's ten factors are covered.

## Run

```bash
pip install -r requirements.txt
python run.py          # tables and chart from the committed files
python -m pytest       # 67 tests, about 50 seconds
python get_data.py     # optional: download the files again; history can be revised
```

## Tests

* `tests/test_french.py`: the parser reads the monthly block and not the annual one, turns the missing code into a blank, and reads daily dates.
* `tests/test_managed.py`: realized variance, the managed return and the regression worked by hand on three or four numbers; the weight for a month does not change when later data change; on simulated returns with constant volatility the mean alpha over 60 samples is near zero, and with persistent volatility and a constant mean return it is positive.
* `tests/test_oos.py`: a given c is used unchanged; the appraisal ratio, the expected t and the gap worked by hand; changing every return and variance after the cut leaves c and the in sample results alone; the gap has about unit spread on simulated samples where the effect continues; the committed out of sample table is what the code produces and supports each statement above.
* `tests/test_reset.py`: the yearly constant worked by hand; the constant for a year is the one a run ending the previous December would set, with all earlier months or a window; changing every return and variance from a January on leaves that year's constant and all earlier months alone; when simulated volatility steps up, only the window brings the managed risk back to the factor's; the committed table is what the code produces and supports each statement in the section on resetting c.
* `tests/test_target.py`: the historical variance and both weights worked by hand, with and without a cap; the weight is one when last month was as volatile as the history; the variance target is the managed factor with c equal to the historical variance; changing every return and variance from a January on leaves that year's target and all earlier months alone; on simulated data the variance target overshoots and the volatility target does less; the committed table is what the code produces and supports each statement in the section on targets.
* `tests/test_cap.py`: the cap worked by hand; no cap and a cap above every weight change nothing; a cap below every weight gives the factor itself, with the same Sharpe ratio and no alpha; a higher cap binds in no more months and only the binding months change; the result is the same as the cap inside the target function; the committed table is what the code produces and supports each statement in the section on the cap.
* `tests/test_replication.py`: the committed files give the paper's observation counts exactly and alphas within 0.4 of the published ones, and the committed output table is what the code produces.

## Reference

Moreira, A., and Muir, T. (2017). Volatility-Managed Portfolios. Journal of Finance 72(4), 1611 to 1644.

Cederburg, S., O'Doherty, M. S., Wang, F., and Yan, X. (2020). On the performance of volatility-managed portfolios. Journal of Financial Economics 138(1), 95 to 117.
