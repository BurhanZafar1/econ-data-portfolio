# 14 · Soybean crush margin from public benchmark prices, 1992 to 2026

## The problem

A soybean processor buys soybeans and sells two products, meal and oil. The gap between the value of the products and the cost of the beans is the gross crush margin, and it is the main driver of earnings in oilseed processing. This project builds a monthly crush margin from three public price series, describes how large and how stable it has been, and measures which of the three prices moves it.

## Why it matters

Anyone valuing a processor or lending to one needs a view on what a normal margin is and how fast an unusual margin fades. A margin that returns to its average within a year supports a different forecast than one that drifts.

## Data

Three monthly series from FRED, downloaded 2026-12-08 to `data/raw/` (about 40 KB); `get_data.py` refreshes them. The source is the IMF Primary Commodity Prices release. All three are period averages in nominal US dollars per metric ton, 1992-01 to 2026-10 (418 months, none missing).

* `PSOYBUSDM`: global price of soybeans. https://fred.stlouisfed.org/series/PSOYBUSDM
* `PSMEAUSDM`: global price of soybean meal. https://fred.stlouisfed.org/series/PSMEAUSDM
* `PSOILUSDM`: global price of soybean oil. https://fred.stlouisfed.org/series/PSOILUSDM

A second source is used only to check the first: the World Bank Commodity Price Data (the Pink Sheet), monthly prices workbook dated "Updated on December 02, 2026", retrieved 2026-12-09 from https://www.worldbank.org/en/research/commodity-markets. The columns Soybeans, Soybean meal and Soybean oil (nominal US dollars per metric ton) from 1992-01 to 2026-11 are extracted to `data/raw/pink_sheet_soy_complex.csv` (12 KB). The workbook URL and its SHA-256 are in `data/raw/pink_sheet_source.json`. From January 2025 the Pink Sheet quotes US soybeans FOB US Gulf, US 48 percent protein meal FOB Rotterdam and US crude degummed oil FOB US Gulf; earlier years use other European and Brazilian quotes, listed in the workbook's Description sheet.

## Method in plain words

1. **Margin.** One 60 pound bushel of soybeans is taken to give 44 pounds of meal and 11 pounds of oil, the convention behind the exchange "board crush". Per metric ton of soybeans that is 44/60 ton of meal and 11/60 ton of oil.

   $$\text{margin}_t = \tfrac{44}{60}P^{meal}_t + \tfrac{11}{60}P^{oil}_t - P^{soy}_t$$

   The result is converted to US dollars per bushel (36.7437 bushels per metric ton). It is a gross margin: before processing cost, energy, freight and local basis.
2. **Yield sensitivity.** The margin is recomputed with 10.5 and 12 pounds of oil and with 47.5 pounds of meal.
3. **What moves it.** The monthly change in the margin is an exact sum of a meal part, an oil part and a soybean part. The share of each part is its covariance with the total change divided by the variance of the total change. The three shares sum to one.
4. **Persistence.** An AR(1) regression of the margin on its own previous month gives the half life of a deviation from the average, and an augmented Dickey-Fuller test checks whether the margin returns to an average at all.
5. **Second source check.** The two sources quote different markets, so their price levels differ. The monthly percent change is comparable. For each price, the gap is the percent change in the IMF series minus the percent change in the Pink Sheet series. The gaps from 1992-02 to 2026-08 (415 months) show how large a disagreement is ordinary, and the gaps in 2026-09 and 2026-10 are ranked against them.

## How to run

```bash
cd projects/14-soybean-crush-margin
python3 -m venv .venv && source .venv/bin/activate   # tested on Python 3.13
pip install -r requirements.txt
python run.py      # rewrites output/: every table, chart and number below
pytest             # 19 tests: hand calculations, trade unit cross-check, known AR(1), statsmodels cross-check, second source check
python get_data.py # optional: download the latest FRED vintage
```

To refresh the Pink Sheet extract, download the monthly prices workbook from the World Bank page above and run `python get_pink_sheet.py path/to/CMO-Historical-Data-Monthly.xlsx`. The download is a manual step because the World Bank file server refused Python's default client on 2026-12-09.

`run.py` stops if any sanity check fails.

## Results

| Period | Months | Mean margin (USD per bushel) | Standard deviation | Lowest | Highest | Mean margin as percent of soybean cost | Mean oil share of product value (percent) |
|---|---|---|---|---|---|---|---|
| 1992-01 to 1999-12 | 96 | 0.50 | 0.25 | 0.07 | 1.15 | 8.0 | 38.5 |
| 2000-01 to 2006-12 | 84 | 0.57 | 0.15 | 0.27 | 0.89 | 10.4 | 36.2 |
| 2007-01 to 2013-12 | 84 | 0.62 | 0.18 | 0.09 | 1.07 | 5.6 | 40.0 |
| 2014-01 to 2020-12 | 84 | 0.97 | 0.33 | 0.34 | 1.90 | 10.1 | 32.5 |
| 2021-01 to 2026-10 | 70 | 1.62 | 0.86 | 0.59 | 5.01 | 12.8 | 44.0 |

![Gross crush margin](output/fig1_crush_margin.png)

* **The margin was stable for three decades and then was not.** From 1992 to 2020 it averaged 0.66 dollars per bushel and never exceeded 1.90. Since 2021 it has averaged 1.62, and 22 months have been above the old record.
* **Before 2021 the margin returned to its average quickly.** Through 2020 the AR(1) coefficient is 0.907 (standard error 0.023), which implies a half life of about 7 months around a long run level of 0.68 dollars, and the Dickey-Fuller test rejects a unit root (p = 0.036). On the full sample the coefficient is 0.98 and the test does not reject (p = 0.93). The data cannot yet say whether the margin has moved to a higher level or is in a long excursion, so a forecast that assumes a return to the pre 2021 average within a year rests on the older sample only.
* **Meal moves the margin most from month to month.** Meal accounts for 64 percent of the variance of monthly margin changes, oil 23 percent and soybeans 13 percent. With the sample ended at 2026-08 the shares are 53, 26 and 21 percent.
* **Oil carries more of the product value than before.** Oil was 38 percent of product value on average over the whole sample, 32.5 percent in 2014 to 2020 and 44 percent since 2021, with a peak of 57 percent in 2026-06.

![Oil share of product value](output/fig2_oil_share.png)

* **The level depends on the yield assumption; the pattern does not.** The full sample mean is 0.82 dollars per bushel under the board convention, 0.65 with 10.5 pounds of oil, 1.17 with 12 pounds of oil and 1.31 with 47.5 pounds of meal (`output/yield_sensitivity.csv`).

## Second source check of 2026-09 and 2026-10

The two highest margins in the sample, 4.60 and 5.01 dollars, come from a 32.8 percent rise in the IMF meal price in 2026-09. The World Bank Pink Sheet was used to check that rise.

| Price | Month | IMF change (percent) | Pink Sheet change (percent) | Gap (percentage points) | Share of the 415 earlier months with a gap at least as large (percent) |
|---|---|---|---|---|---|
| Soybeans | 2026-09 | 7.3 | 8.7 | -1.4 | 42.9 |
| Soybeans | 2026-10 | -4.8 | -1.7 | -3.0 | 19.0 |
| Meal | 2026-09 | 32.8 | 10.1 | 22.7 | 0.0 |
| Meal | 2026-10 | 0.0 | 1.3 | -1.3 | 66.5 |
| Oil | 2026-09 | 1.2 | -1.5 | 2.7 | 34.9 |
| Oil | 2026-10 | -2.6 | -4.3 | 1.6 | 51.8 |

![Soybean meal in two sources](output/fig3_second_source.png)

* **The direction is confirmed and the size is not.** Both sources show meal rising in 2026-09 and staying up in 2026-10. The Pink Sheet rise is 10.1 percent, about a third of the IMF rise. The 22.7 point gap is the largest in the 417 months the two sources share. The largest before it was 22.3 points in 2004-08, and the standard deviation of the gap through 2026-08 is 4.2 points.
* **Soybeans and oil agree in both months.** Their gaps are between 1.4 and 3.0 points, which is ordinary. Through 2026-08 the monthly changes of the two sources have correlations of 0.81 for soybeans, 0.76 for meal and 0.80 for oil.
* **Part of the IMF jump looks like a catch up.** The IMF meal price was 71 percent of the Pink Sheet price in 2026-06, the lowest ratio in the sample, and 109 percent in 2026-09. The ratio has ranged from 0.71 to 1.28 since 1992, so the 2026-09 level is inside the range the two sources have shown before. The check cannot tell which source is closer to the price a processor received.
* **The Pink Sheet also shows very high margins in 2026, with a different timing.** The same formula on Pink Sheet prices gives 3.16 dollars in 2026-08, 2.72 in 2026-09 and 2.74 in 2026-10, after a peak of 4.44 in 2026-05. Its highest value through 2025 was 3.27. So a second source supports a 2026 margin well above the 1992 to 2020 range, and it does not support a new record in 2026-09 and 2026-10. The Pink Sheet margin is a rough comparison only: it mixes delivery points (meal in Rotterdam, soybeans and oil at the US Gulf since 2025), it averages 0.56 dollars over the whole sample and it is negative in 25 percent of months, which a margin a processor could lock in would not be.
* **What this means for the results above.** The numbers that end the sample at 2026-08 are the safer ones to quote. The 2026-09 and 2026-10 margins of 4.60 and 5.01 dollars rest on a meal price move that one second source confirms only in part.

Every number in this section is in `output/second_source_check.csv` or under `second_source_check` in `output/headline.json`.

## Limits

* **The last two months are only partly confirmed.** The meal series rises 32.8 percent in 2026-09 and is almost unchanged in 2026-10, which gives margins of 4.60 and 5.01 dollars, the two highest in the sample. Without them the highest is 2.99 (2026-08). The World Bank Pink Sheet shows a 10.1 percent rise in the same month (see the section above), and the IMF revises recent months, so numbers that include these two months are reported next to numbers that do not. A check against a US cash quote (USDA AMS) has not been done.
* **This is not the exchange board crush.** The three IMF benchmarks are monthly averages and the FRED notes do not state that they refer to the same market and delivery month. The margin is an approximation of the margin a processor could lock in.
* **Gross, nominal and global.** Processing costs, energy, freight, basis and inflation are left out. A dollar of margin in 1995 is worth more than a dollar in 2025; the margin as a percent of soybean cost is the comparable column.
* **Fixed yields.** Actual oil and meal yields vary by crop year and plant.
* **The AR(1) and the Dickey-Fuller test are descriptive.** They do not identify why margins rose after 2021. Demand for soybean oil as a biofuel feedstock is a common explanation and it fits the rise in the oil share, but this project does not test it.

## Files

* `src/crush_margin/data.py`: loads and checks the monthly panel.
* `src/crush_margin/margin.py`: margin, variance shares, AR(1) half life, period summary.
* `src/crush_margin/crosscheck.py`: Pink Sheet parser, gap in monthly changes between two sources, ranking of a month's gap against history.
* `get_pink_sheet.py`: builds the Pink Sheet extract from a downloaded workbook.
* `output/monthly_margin.csv`: prices and margin by month. `output/summary_by_period.csv`, `output/yield_sensitivity.csv` and `output/headline.json` hold every number quoted above.
