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

## Method in plain words

1. **Margin.** One 60 pound bushel of soybeans is taken to give 44 pounds of meal and 11 pounds of oil, the convention behind the exchange "board crush". Per metric ton of soybeans that is 44/60 ton of meal and 11/60 ton of oil.

   $$\text{margin}_t = \tfrac{44}{60}P^{meal}_t + \tfrac{11}{60}P^{oil}_t - P^{soy}_t$$

   The result is converted to US dollars per bushel (36.7437 bushels per metric ton). It is a gross margin: before processing cost, energy, freight and local basis.
2. **Yield sensitivity.** The margin is recomputed with 10.5 and 12 pounds of oil and with 47.5 pounds of meal.
3. **What moves it.** The monthly change in the margin is an exact sum of a meal part, an oil part and a soybean part. The share of each part is its covariance with the total change divided by the variance of the total change. The three shares sum to one.
4. **Persistence.** An AR(1) regression of the margin on its own previous month gives the half life of a deviation from the average, and an augmented Dickey-Fuller test checks whether the margin returns to an average at all.

## How to run

```bash
cd projects/14-soybean-crush-margin
python3 -m venv .venv && source .venv/bin/activate   # tested on Python 3.13
pip install -r requirements.txt
python run.py      # rewrites output/: every table, chart and number below
pytest             # 11 tests: hand calculations, trade unit cross-check, known AR(1), statsmodels cross-check
python get_data.py # optional: download the latest FRED vintage
```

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

## Limits

* **The last two months need checking.** The meal series rises 32.8 percent in 2026-09 and is almost unchanged in 2026-10, which gives margins of 4.60 and 5.01 dollars, the two highest in the sample. Without them the highest is 2.99 (2026-08). These two values have not been confirmed against a second source, and the IMF revises recent months, so numbers that include them are reported next to numbers that do not.
* **This is not the exchange board crush.** The three IMF benchmarks are monthly averages and the FRED notes do not state that they refer to the same market and delivery month. The margin is an approximation of the margin a processor could lock in.
* **Gross, nominal and global.** Processing costs, energy, freight, basis and inflation are left out. A dollar of margin in 1995 is worth more than a dollar in 2025; the margin as a percent of soybean cost is the comparable column.
* **Fixed yields.** Actual oil and meal yields vary by crop year and plant.
* **The AR(1) and the Dickey-Fuller test are descriptive.** They do not identify why margins rose after 2021. Demand for soybean oil as a biofuel feedstock is a common explanation and it fits the rise in the oil share, but this project does not test it.

## Files

* `src/crush_margin/data.py`: loads and checks the monthly panel.
* `src/crush_margin/margin.py`: margin, variance shares, AR(1) half life, period summary.
* `output/monthly_margin.csv`: prices and margin by month. `output/summary_by_period.csv`, `output/yield_sensitivity.csv` and `output/headline.json` hold every number quoted above.
