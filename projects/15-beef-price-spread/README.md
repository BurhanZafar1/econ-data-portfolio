# 15 · Farm to retail price spread for Choice beef, 1970 to 2026

## The problem

A pound of beef in the grocery store costs about twice what the cattle feeder was paid for the animal behind it. The gap is the farm to retail price spread. This project measures how the retail beef dollar has been divided between the farm, the packer and the retailer since 1970, and how much of a change in the farm value reaches the retail value, how fast, and whether rises and falls are passed on alike.

## Why it matters

The spread is the gross margin of everything between the feedlot and the checkout. A lender or analyst looking at a packer, a retailer or a cattle feeder needs to know how the margin has moved and who absorbs a swing in cattle prices in the months before retail prices catch up.

## Data

USDA Economic Research Service, Meat Price Spreads, downloaded 2026-12-14 (the ERS page said "Updated: 12/10/2026"). https://www.ers.usda.gov/data-products/meat-price-spreads

* Historical monthly price spread data for beef, pork and broilers: monthly, 1970-01 to 2025-12. Only the Choice beef rows are kept, as published, in `data/raw/choice_beef_historical.csv` (498 KB).
* Choice beef values and spreads and the all-fresh retail value: the last 24 months, 2024-12 to 2026-11, kept whole in `data/raw/choice_beef_current.csv` (51 KB). It supplies the 11 months of 2026.

`get_data.py` refreshes both files; the URLs, retrieval date and SHA-256 of each download are in `data/raw/source.json`. ERS builds the retail value from Bureau of Labor Statistics retail prices and the farm and wholesale values from USDA Agricultural Marketing Service reports.

The panel has 683 months, 1970-01 to 2026-11, none missing. In the 13 months that both files cover, the largest difference between them is 0.08 cent a pound, which is rounding (the current file is rounded to 0.1 cent). `run.py` stops if the two files disagree by more than 0.11 cent.

One more series is the deflator for the section on real terms. The source is the US Bureau of Labor Statistics and the file comes from FRED, downloaded 2026-12-16.

* `CPIAUCSL`: Consumer Price Index for All Urban Consumers, all items, US city average, seasonally adjusted, 1982 to 1984 = 100. https://fred.stlouisfed.org/series/CPIAUCSL

`get_cpi.py` refreshes it into `data/raw/CPIAUCSL.csv`; the URL, retrieval date and SHA-256 are in `data/raw/cpi_source.json`. The CPI has no value for 2025-10. The file as downloaded has that month blank, and the federal government shutdown of that autumn is the likely reason. The project fills that one month with the geometric mean of 2025-09 and 2025-11, as project 14 does, and records the fill in `output/headline.json`.

All values are in nominal cents per pound of retail equivalent unless a table says otherwise. Each stage is expressed per pound of beef sold at retail, so the values can be subtracted from each other.

* Retail value: the average value at the grocery store of the cuts from a Choice steer.
* Wholesale value: the value of the boxed beef the packer sells.
* Net farm value: the value of the live steer needed for one retail pound, less the value of the hide and offal.

## Method in plain words

1. **Spreads and shares.** The retail value is split into three parts that add up exactly:

   $$\text{retail}_t = \text{farm}_t + (\text{wholesale}_t - \text{farm}_t) + (\text{retail}_t - \text{wholesale}_t)$$

   the farm value, the farm to wholesale spread (slaughter and packing) and the wholesale to retail spread (distribution and retailing). Dividing by the retail value gives three shares that sum to one.
2. **Pass through regression.** Regress each month's change in the log retail value on this month's and the previous six months' changes in the log farm value, with separate coefficients for rises and falls, as in project 07.

   $$\Delta r_t = a + \sum_{k=0}^{6} \beta^{+}_{k}\,\Delta f^{+}_{t-k} + \sum_{k=0}^{6} \beta^{-}_{k}\,\Delta f^{-}_{t-k} + \varepsilon_t$$

   with $\Delta f^{+} = \max(\Delta f, 0)$ and $\Delta f^{-} = \min(\Delta f, 0)$. The sum of the $\beta^{+}_k$ is the long run elasticity of the retail value to a rise in the farm value, and the sum of the $\beta^{-}_k$ the elasticity to a fall. Running sums over the first months give the response after 0, 1, 2 and more months.
3. **Uncertainty.** Newey and West (1987) standard errors, written out in numpy and checked against statsmodels in a test. The test of equal response to rises and falls uses a t reference distribution.
4. **Real terms.** Each month's values are multiplied by the CPI of the last month of the sample and divided by the CPI of their own month, which states them in cents of 2026-11. Every value of a month is scaled by the same factor, so the three parts still add up and the shares do not change. Only the cents columns of the period table are repeated.
5. **Checks.** The same regression with lags of 3 and 12 months, on 1970 to 1999 and 2000 onward separately, without the retail changes of 2020, and in cents in place of logs.

## How to run

```bash
cd projects/15-beef-price-spread
python3 -m venv .venv && source .venv/bin/activate   # Python 3.11+ (tested on 3.13)
pip install -r requirements.txt
python run.py      # rewrites output/: every table, chart and number below
pytest             # 35 tests: hand calculations, exact recovery, statsmodels cross-check
python get_data.py # optional: download the latest ERS release
python get_cpi.py  # optional: download the latest CPI from FRED
```

`run.py` stops if any sanity check fails.

## Results

### Who gets the retail beef dollar

Means of monthly values, nominal cents per retail pound (`output/summary_by_period.csv`):

| Period | Retail value | Net farm value | Farm to retail spread | Farm share | Farm to wholesale share | Wholesale to retail share |
|---|---|---|---|---|---|---|
| 1970 to 1979 | 145.1 | 92.1 | 53.1 | 63.6% | 12.1% | 24.4% |
| 1980 to 1989 | 238.6 | 140.1 | 98.5 | 58.7% | 9.5% | 31.9% |
| 1990 to 1999 | 283.9 | 148.2 | 135.7 | 52.2% | 7.9% | 39.9% |
| 2000 to 2009 | 383.7 | 176.8 | 206.9 | 46.1% | 9.6% | 44.2% |
| 2010 to 2019 | 556.0 | 267.0 | 288.9 | 48.1% | 8.4% | 43.5% |
| 2020-01 to 2026-11 | 814.1 | 376.0 | 438.1 | 45.4% | 10.8% | 43.7% |

![Shares of the retail beef dollar](output/fig2_shares.png)

* **The farm share fell from 64 percent in the 1970s to 46 percent in the 2000s and has had no trend since.** Between the 1970s and the period since 2020 the farm share fell 18.1 points, the wholesale to retail share rose 19.4 points and the farm to wholesale share fell 1.2 points. The whole shift went to the stage between the packer's door and the checkout, and almost all of it happened before 2000.
* **The lowest farm share on record came in 2020 and 2021.** The monthly low is 31.1 percent in 2020-06, and the yearly mean for 2021 is 36.9 percent, the lowest year since 1970. The farm to wholesale share was 21.4 percent in 2021 against 6 to 12 percent in every year from 1990 to 2018. Packing plants closed for a time in the spring of 2020; the data here cannot say why the wide packing spread lasted through 2021.
* **The farm share has since recovered.** It averaged 53.5 percent in 2025 and 52.0 percent in the first 11 months of 2026, while the farm to wholesale share fell to 3.4 percent in 2026, the lowest yearly figure in the data. Cattle have been expensive relative to boxed beef.

![Value at three stages](output/fig1_values.png)

### The same values in real terms

The cents columns above mix beef with the general price level: consumer prices rose by a factor of 8.9 between 1970-01 and 2026-11. Here every month is converted to 2026-11 cents with the CPI: real value = nominal value × CPI in 2026-11 ÷ CPI in that month. Means of monthly values, 2026-11 cents per retail pound (`output/summary_by_period_real.csv`):

| Period | Retail value | Wholesale value | Net farm value | Farm to wholesale spread | Wholesale to retail spread | Farm to retail spread |
|---|---|---|---|---|---|---|
| 1970 to 1979 | 932.3 | 706.8 | 594.5 | 112.3 | 225.6 | 337.8 |
| 1980 to 1989 | 777.4 | 531.6 | 457.4 | 74.3 | 245.8 | 320.1 |
| 1990 to 1999 | 642.6 | 387.8 | 337.5 | 50.3 | 254.8 | 305.1 |
| 2000 to 2009 | 667.1 | 371.8 | 307.7 | 64.1 | 295.3 | 359.4 |
| 2010 to 2019 | 789.0 | 446.0 | 379.8 | 66.2 | 343.0 | 409.2 |
| 2020-01 to 2026-11 | 914.2 | 515.0 | 417.5 | 97.5 | 399.2 | 496.7 |

![Value at three stages in real terms](output/fig4_real_values.png)

* **Beef at the store costs about what it did in the 1970s.** In nominal cents the retail value since 2020 is 5.6 times its 1970s mean. In 2026-11 cents it is 0.98 times: 914 against 932. In between it fell by 31 percent, to 643 in the 1990s, and has risen in each period since.
* **The farm value has not come back.** The real net farm value fell by 48 percent between the 1970s and the 2000s, from 595 to 308, and its mean since 2020 is 418, which is 70 percent of the 1970s level. The retail value is 18 cents lower than in the 1970s and the farm value 177 cents lower.
* **The wholesale to retail spread has risen in every period.** It went from 226 to 399 real cents, a factor of 1.77, and a straight line through the monthly series rises 3.4 real cents a year (a description of the series, with no test attached). The fall in the farm value (177 cents) and the rise in this spread (174 cents) are almost the same size, which is the shift in shares above seen in constant cents.
* **The farm to wholesale spread fell and came back.** It was 112 real cents in the 1970s, 50 in the 1990s and 98 since 2020. The last figure is pulled up by 2020 and 2021, when the yearly means were 160 and 195. In the first 11 months of 2026 it is 35, the lowest year in the data.
* **2025 and 2026 are high years at every stage but the packer's.** The real retail value averaged 1,033 in the first 11 months of 2026, the third highest year after 1973 (1,060) and 1979 (1,034). The real net farm value was 525 in 2025 and 538 in 2026, the highest since 1980 and still below every year from 1970 to 1975. The highest single months remain 1973-09 for the retail value (1,115) and 1973-08 for the farm value (864).
* **What the deflator does and does not do.** The CPI measures what consumers pay for everything they buy. It makes cents of different years comparable in purchasing power. It is not an index of the costs of packing or retailing, such as labor, energy and transport, so a real spread is not a spread after costs. Beef is itself a small part of the CPI. The CPI is seasonally adjusted and revised and the beef values are not seasonally adjusted, which matters little for means over years. One month (2025-10) is interpolated.

Every number in this section is in `output/summary_by_period_real.csv`, `output/yearly_real.csv` or under `real_terms` in `output/headline.json`. The monthly real values and the CPI are in `output/monthly_spreads_real.csv`.

### Pass through of the farm value to the retail value

Long run elasticities over seven months (the same month and six lags), Newey and West standard errors in parentheses (`output/pass_through.csv`):

| Sample | Months | Farm value rises | Farm value falls | p value, rises equal falls | R squared |
|---|---|---|---|---|---|
| All months | 676 | 0.58 (0.06) | 0.60 (0.07) | 0.85 | 0.42 |
| 1970 to 1999 | 353 | 0.61 (0.05) | 0.53 (0.05) | 0.25 | 0.69 |
| 2000 onward | 323 | 0.54 (0.13) | 0.66 (0.14) | 0.55 | 0.28 |
| All months except 2020 | 664 | 0.56 (0.05) | 0.56 (0.05) | 0.98 | 0.50 |

Response of the retail value after 0, 1, 2 and 6 months, all months (`output/cumulative_response.csv`):

| Months after | Farm value rises | Farm value falls | p value, rises equal falls |
|---|---|---|---|
| 0 | 0.21 (0.04) | 0.13 (0.03) | 0.17 |
| 1 | 0.42 (0.05) | 0.29 (0.05) | 0.08 |
| 2 | 0.51 (0.05) | 0.36 (0.05) | 0.07 |
| 6 | 0.58 (0.06) | 0.60 (0.07) | 0.85 |

![Cumulative response](output/fig3_response.png)

* **A 10 percent change in the farm value moves the retail value by about 6 percent within seven months, in either direction.** With the farm value near half of the retail value, an elasticity near 0.6 is roughly cent for cent. The regression in cents agrees in size but is less precise: 1.25 cents of retail per cent of farm value for rises (standard error 0.19) and 1.28 for falls (0.24) over all months, and 0.91 and 0.82 on 1970 to 1999. Neither is clearly different from one for one in the full sample.
* **Over seven months there is no evidence that rises are passed on more fully than falls.** The p value is 0.85 over all months and no sample or lag length gives a p value below 0.05 for the long run difference (the lowest is 0.09, for 1970 to 1999 with three lags).
* **Before 2000, rises reached the store faster than falls.** On 1970 to 1999 the same month response was 0.28 to a rise against 0.11 to a fall (p below 0.001), and the gap was still there after two months (0.56 against 0.38, p = 0.008). By six months it had closed. So the asymmetry was one of timing, not of size.
* **Since 2000 that pattern is gone, and retail prices follow the farm value less closely.** The same month response to a rise is 0.05 (standard error 0.06), and the regression explains 28 percent of monthly retail changes against 69 percent before 2000. The long run elasticities are similar to the earlier period but their standard errors are more than twice as large.
* **Leaving out 2020 changes little.** The retail value moved more in 2020-05 (up 17.7 percent) and 2020-07 (down 9.5 percent) than in any other month since 1970. Without the retail changes of 2020 both elasticities are 0.56.

## Limits

* **Spreads are not profits.** A spread is the gross margin of a whole stage and covers labor, transport, energy, packaging, shrink and profit. A wider wholesale to retail spread can reflect higher costs or more services sold with the beef, and this project cannot tell those apart.
* **Nominal values in the main tables.** The first period table and the regression in cents are not adjusted for inflation. The section on real terms repeats the period table in 2026-11 cents with the CPI, which is a consumer price index and not an index of packing or retailing costs. The shares do not depend on the price level, and the pass through regressions are run on nominal values only.
* **The regression describes timing, not cause.** The farm value and the retail value both respond to consumer demand, so part of the measured pass through is common movement. The farm value is treated as given, which is a simplification.
* **Constructed series.** ERS builds the three values from national average prices and conversion factors between live weight, wholesale weight and retail weight, described in the documentation on the ERS page. They are summary measures and not the prices of any one firm.
* **Choice beef only.** Results need not hold for ground beef from cull cows, for pork or for poultry. The historical file also holds pork and broilers, which are not used here.
* **The 2026 months are preliminary** and rounded to 0.1 cent; ERS revises recent months.
* **Seven months may be too short** for the full response. With 12 lags the long run elasticities are 0.64 for rises and 0.54 for falls over all months, within one standard error of the six lag figures.

## References

* Newey, W. K. and West, K. D. (1987). A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix. Econometrica 55(3).
* Newey, W. K. and West, K. D. (1994). Automatic lag selection in covariance matrix estimation. Review of Economic Studies 61(4).
* Peltzman, S. (2000). Prices rise faster than they fall. Journal of Political Economy 108(3).
* US Bureau of Labor Statistics. Consumer Price Index for All Urban Consumers: All Items in US City Average (CPIAUCSL), retrieved from FRED, Federal Reserve Bank of St. Louis. https://fred.stlouisfed.org/series/CPIAUCSL
* USDA Economic Research Service. Meat Price Spreads, data and documentation. https://www.ers.usda.gov/data-products/meat-price-spreads
