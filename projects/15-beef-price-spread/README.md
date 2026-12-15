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

All values are in nominal cents per pound of retail equivalent. Each stage is expressed per pound of beef sold at retail, so the values can be subtracted from each other.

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
4. **Checks.** The same regression with lags of 3 and 12 months, on 1970 to 1999 and 2000 onward separately, without the retail changes of 2020, and in cents in place of logs.

## How to run

```bash
cd projects/15-beef-price-spread
python3 -m venv .venv && source .venv/bin/activate   # Python 3.11+ (tested on 3.13)
pip install -r requirements.txt
python run.py      # rewrites output/: every table, chart and number below
pytest             # 22 tests: hand calculations, exact recovery, statsmodels cross-check
python get_data.py # optional: download the latest ERS release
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
* **Nominal values.** The spreads in cents are not adjusted for inflation, so the cents columns of the period table show growth that is partly the general price level. The shares and the log regression do not depend on the price level.
* **The regression describes timing, not cause.** The farm value and the retail value both respond to consumer demand, so part of the measured pass through is common movement. The farm value is treated as given, which is a simplification.
* **Constructed series.** ERS builds the three values from national average prices and conversion factors between live weight, wholesale weight and retail weight, described in the documentation on the ERS page. They are summary measures and not the prices of any one firm.
* **Choice beef only.** Results need not hold for ground beef from cull cows, for pork or for poultry. The historical file also holds pork and broilers, which are not used here.
* **The 2026 months are preliminary** and rounded to 0.1 cent; ERS revises recent months.
* **Seven months may be too short** for the full response. With 12 lags the long run elasticities are 0.64 for rises and 0.54 for falls over all months, within one standard error of the six lag figures.

## References

* Newey, W. K. and West, K. D. (1987). A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix. Econometrica 55(3).
* Newey, W. K. and West, K. D. (1994). Automatic lag selection in covariance matrix estimation. Review of Economic Studies 61(4).
* Peltzman, S. (2000). Prices rise faster than they fall. Journal of Political Economy 108(3).
* USDA Economic Research Service. Meat Price Spreads, data and documentation. https://www.ers.usda.gov/data-products/meat-price-spreads
