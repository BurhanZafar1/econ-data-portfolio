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

One more FRED series, downloaded 2026-12-10, is the deflator for the section on real terms. The source is the US Bureau of Labor Statistics.

* `CPIAUCSL`: Consumer Price Index for All Urban Consumers, all items, US city average, seasonally adjusted, 1982 to 1984 = 100. https://fred.stlouisfed.org/series/CPIAUCSL

The CPI has no value for 2025-10. The file as downloaded has that month blank, and the federal government shutdown of that autumn is the likely reason. The project fills that one month with the geometric mean of 2025-09 and 2025-11 and records the fill in `output/headline.json`.

A second source is used only to check the first: the World Bank Commodity Price Data (the Pink Sheet), monthly prices workbook dated "Updated on December 02, 2026", retrieved 2026-12-09 from https://www.worldbank.org/en/research/commodity-markets. The columns Soybeans, Soybean meal and Soybean oil (nominal US dollars per metric ton) from 1992-01 to 2026-11 are extracted to `data/raw/pink_sheet_soy_complex.csv` (12 KB). The workbook URL and its SHA-256 are in `data/raw/pink_sheet_source.json`. From January 2025 the Pink Sheet quotes US soybeans FOB US Gulf, US 48 percent protein meal FOB Rotterdam and US crude degummed oil FOB US Gulf; earlier years use other European and Brazilian quotes, listed in the workbook's Description sheet.

Two more series from the same IMF release, downloaded from FRED on 2026-12-13 (FRED page last updated 2026-12-01), are used only in the section on crop price volatility. Both are period averages in nominal US dollars per metric ton, 1992-01 to 2026-10, none missing (about 25 KB together).

* `PMAIZMTUSDM`: global price of corn. https://fred.stlouisfed.org/series/PMAIZMTUSDM
* `PWHEAMTUSDM`: global price of wheat. https://fred.stlouisfed.org/series/PWHEAMTUSDM

The last source is used only in the section on biofuel: the US Energy Information Administration (EIA) Monthly Energy Review, Table 10.4a (biodiesel) and Table 10.4b (renewable diesel fuel), downloaded 2026-12-12. The two production series in million gallons a month (`BDPRMUS` from 2001-01 and `B1PRMUS` from 2011-01, both to 2026-08) are kept as published in `data/raw/eia_biomass_diesel.csv` (34 KB); `get_eia.py` refreshes them, and the table URLs and checksums are in `data/raw/eia_source.json`. https://www.eia.gov/totalenergy/data/monthly/

## Method in plain words

1. **Margin.** One 60 pound bushel of soybeans is taken to give 44 pounds of meal and 11 pounds of oil, the convention behind the exchange "board crush". Per metric ton of soybeans that is 44/60 ton of meal and 11/60 ton of oil.

   $$\text{margin}_t = \tfrac{44}{60}P^{meal}_t + \tfrac{11}{60}P^{oil}_t - P^{soy}_t$$

   The result is converted to US dollars per bushel (36.7437 bushels per metric ton). It is a gross margin: before processing cost, energy, freight and local basis.
2. **Yield sensitivity.** The margin is recomputed with 10.5 and 12 pounds of oil and with 47.5 pounds of meal.
3. **What moves it.** The monthly change in the margin is an exact sum of a meal part, an oil part and a soybean part. The share of each part is its covariance with the total change divided by the variance of the total change. The three shares sum to one.
4. **Persistence.** An AR(1) regression of the margin on its own previous month gives the half life of a deviation from the average, and an augmented Dickey-Fuller test checks whether the margin returns to an average at all.
5. **Second source check.** The two sources quote different markets, so their price levels differ. The monthly percent change is comparable. For each price, the gap is the percent change in the IMF series minus the percent change in the Pink Sheet series. The gaps from 1992-02 to 2026-08 (415 months) show how large a disagreement is ordinary, and the gaps in 2026-09 and 2026-10 are ranked against them.
6. **Real terms.** Each month's margin is multiplied by the CPI of the last month of the sample and divided by the CPI of its own month, which states it in dollars of the last month. The period table, the AR(1) and the Dickey-Fuller test are repeated on that series, and a least squares line through 1992 to 2020 measures the trend with and without inflation.
7. **A break at an unknown date.** The margin is modeled as an AR(1) whose intercept may step once to a new value. For every candidate month an F statistic compares the model with the step against the model without it, and the test statistic is the largest F (the sup F test of Andrews, 1993). The first and last 15 percent of months cannot be break dates, because a level needs enough months on each side to be estimated. The largest of about 290 F statistics is not read against the ordinary F table. It is read two ways: against the published large sample values for this test (7.12, 8.68 and 12.16 at the 10, 5 and 1 percent levels; Andrews 2003, Econometrica 71(1), Table 1), and against 1,999 series simulated from an AR(1) with no break fitted to the data. The simulation keeps the size of each month's shock and flips its sign at random (a wild bootstrap), so the larger swings after 2021 are carried into the simulated series.
8. **Oil share and biofuel production.** US biomass based diesel production is taken as biodiesel plus renewable diesel, per day, for the 188 months in which the EIA reports both (2011-01 to 2026-08). It is compared with the oil share of product value three ways: in levels, after removing a straight line from each series, and in changes over 12 months (points of share against the log percent change in production). The three are reported side by side because two series that both rise over time are correlated in levels whether or not one has anything to do with the other.

## How to run

```bash
cd projects/14-soybean-crush-margin
python3 -m venv .venv && source .venv/bin/activate   # tested on Python 3.13
pip install -r requirements.txt
python run.py      # rewrites output/: every table, chart and number below (about one minute, most of it the bootstrap)
pytest             # 64 tests: hand calculations, trade unit cross-check, known AR(1), statsmodels cross-check, second source check, deflator, break test, EIA parser and correlation checks, volatility and block bootstrap checks
python get_data.py # optional: download the latest FRED vintage
python get_eia.py  # optional: download the latest EIA Monthly Energy Review tables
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

## The margin in real terms

The table above is in nominal dollars, and consumer prices rose by a factor of 2.44 between 1992-01 and 2026-10. Here every month's margin is converted to 2026-10 dollars with the CPI: real margin = nominal margin × CPI in 2026-10 ÷ CPI in that month.

| Period | Months | Mean nominal margin (USD per bushel) | Mean real margin (2026-10 USD per bushel) | Standard deviation, real | Lowest, real | Highest, real |
|---|---|---|---|---|---|---|
| 1992-01 to 1999-12 | 96 | 0.50 | 1.10 | 0.55 | 0.15 | 2.40 |
| 2000-01 to 2006-12 | 84 | 0.57 | 1.05 | 0.27 | 0.51 | 1.69 |
| 2007-01 to 2013-12 | 84 | 0.62 | 0.95 | 0.29 | 0.13 | 1.67 |
| 2014-01 to 2020-12 | 84 | 0.97 | 1.32 | 0.44 | 0.49 | 2.55 |
| 2021-01 to 2026-10 | 70 | 1.62 | 1.78 | 0.89 | 0.62 | 5.01 |

![Nominal and real crush margin](output/fig4_real_margin.png)

* **Most of the rise in the nominal margin before 2021 was inflation.** The nominal period means climb from 0.50 to 0.97 dollars between the 1990s and 2014 to 2020. In 2026-10 dollars the same means are 1.10, 1.05, 0.95 and 1.32. A straight line through the monthly margin from 1992 to 2020 rises 1.8 cents a year in nominal dollars (Newey-West standard error 0.5) and 0.4 cents a year in real dollars (standard error 0.8, p = 0.63), so the real margin shows no trend over those 29 years.
* **The margin since 2021 is still high in real terms, by less.** The mean since 2021 is 2.46 times the 1992 to 2020 mean in nominal dollars and 1.61 times in real dollars (1.78 against 1.11). With the sample ended at 2026-08 the real ratio is 1.53.
* **Fewer months are records.** In nominal dollars 22 months since 2021 are above the highest margin of 1992 to 2020. In real dollars 13 are, because the earlier peaks of 1994, 1997, 2014 and 2018 were worth 2.3 to 2.5 of today's dollars. Of those 13, 11 are in 2022-08 to 2026-08 and the other two are the partly confirmed months 2026-09 and 2026-10. The highest real margin through 2026-08 is 3.36 dollars in 2022-10.
* **Return to the average looks faster in real terms.** Through 2020 the AR(1) coefficient of the real margin is 0.884 (standard error 0.025), a half life of about 6 months around 1.12 dollars, and the Dickey-Fuller test rejects a unit root (p = 0.003). On the full sample the coefficient is 0.925 and the test does not reject at the 10 percent level (p = 0.14, against 0.93 for the nominal margin). Deflating removes the part of the recent rise that is the general price level, and what is left is still too persistent for the test to call a return to a fixed average.
* **What the deflator does and does not do.** The CPI measures what consumers pay. It makes dollars of different years comparable in purchasing power. It is not an index of crushing costs such as energy, labor and plant, so the real margin is not a margin after costs. The CPI is seasonally adjusted and revised, and one month (2025-10) is interpolated; a one month fill moves no number in this section at the precision shown.

Every number in this section is in `output/summary_by_period_real.csv` or under `real_terms` in `output/headline.json`. The monthly real margin and the CPI are the last two columns of `output/monthly_margin.csv`.

## A break in the level at an unknown date

The sections above split the sample at 2021 by eye. This section lets the data choose the month. The "level" columns are the long run levels the fitted model implies before and after the break, in dollars per bushel.

| Dollars | Sample | Largest F | First month of the new level | Level before | Level after | p value, wild bootstrap | p value, plain bootstrap |
|---|---|---|---|---|---|---|---|
| Nominal | 1992-01 to 2026-10 | 13.2 | 2021-07 | 0.68 | 2.40 | 0.19 | 0.08 |
| Nominal | 1992-01 to 2026-08 | 21.7 | 2021-06 | 0.67 | 1.77 | 0.03 | 0.001 |
| Nominal | 1992-01 to 2020-12 | 16.0 | 2014-07 | 0.56 | 1.06 | 0.03 | 0.01 |
| Real | 1992-01 to 2026-10 | 11.2 | 2021-07 | 1.11 | 2.34 | 0.13 | 0.04 |
| Real | 1992-01 to 2026-08 | 10.2 | 2021-06 | 1.11 | 1.92 | 0.13 | 0.04 |
| Real | 1992-01 to 2020-12 | 4.3 | 2014-07 | 1.03 | 1.45 | 0.53 | 0.42 |

![F statistic by candidate break month](output/fig5_break_test.png)

* **The data put the break in the middle of 2021, where the eye put it.** On both full samples the best single break starts the new level in 2021-07, and with the sample ended at 2026-08 in 2021-06. The fitted level before the break is 0.67 to 0.68 dollars in nominal terms and 1.11 in 2026-10 dollars, close to the 1992 to 2020 means of 0.66 and 1.11.
* **How strong the evidence is depends on the reference.** Every largest F on a sample that includes the years after 2021 is above the large sample 5 percent value of 8.68, and the nominal ones are above the 1 percent value of 12.16. The wild bootstrap is stricter. It gives p = 0.03 for the nominal margin through 2026-08, and 0.13 for the real margin on either sample, which is not a rejection at the usual levels. The plain bootstrap, which redraws shocks as if their size never changed, gives 0.04 for the real margin. The difference between the two is the rise in volatility: the standard deviation of the margin since 2021 is 2.6 times that of 2014 to 2020 in nominal dollars and 2.0 times in real dollars, and a series with shocks that large late in the sample produces a high F by chance more often.
* **The two partly confirmed months weaken the test.** Adding 2026-09 and 2026-10 to the nominal sample lowers the largest F from 21.7 to 13.2 and raises the wild bootstrap p value from 0.03 to 0.19. Two months near 5 dollars are far from any single new level, so a one step model fits worse with them. The fitted new level of 2.40 dollars on that sample leans on those two months and on a lag coefficient of 0.91; the 1.77 through 2026-08 is the safer number.
* **The date is not pinned down.** 2021-06 is the last month the test may choose on the sample through 2026-08, so the estimate sits on the edge of the window. With 10 percent trimmed from each end, so that months up to 2023-03 may be chosen, the date is 2021-07 for the nominal margin and 2021-10 for the real margin. On the nominal sample through 2026-10 it moves to 2022-07, and the wild bootstrap p values with the wider window are between 0.14 and 0.44. When the series is simulated from the fitted model with its break, 90 percent of the estimated dates fall in 2020-07 to 2021-06 for the nominal margin through 2026-08 and in 2010-02 to 2021-06 for the real margin. The figure shows why: for the real margin, a break in 2014 or 2017 fits almost as well as one in 2021.
* **Before 2021, the nominal margin has a break and the real margin does not.** Through 2020 the nominal margin steps up in 2014-07 (largest F 16.0, wild bootstrap p = 0.03, level 0.56 to 1.06 dollars). The real margin shows no break on the same sample (largest F 4.3, p = 0.53). This agrees with the trend result above: in dollars of constant purchasing power the margin of 1992 to 2020 is one regime.
* **A step in the mean with no lag gives a different date on one sample.** Without the AR(1) term the best break is 2021-08 on the full samples and 2017-12 on the samples through 2026-08, with wild bootstrap p values of 0.07 (nominal) and 0.18 (real) through 2026-08. The F statistics of that model are in the hundreds because the margin is persistent, so they are compared only with the simulated series and never with the published table.
* **What the test does and does not say.** It asks whether one permanent step fits better than no step. It does not separate a permanent new level from a long excursion that ends later, it allows only one break, and it holds the lag coefficient fixed across the break. A margin that is close to a random walk makes any such test unreliable, and the full sample nominal margin has an AR(1) coefficient of 0.98. In real terms, with the rise in volatility allowed for, the data through 2026 are compatible with one regime, so the higher level since 2021 is a description of the sample and not yet an established new normal.

Every number in this section is in `output/break_test.csv` or under `level_break` in `output/headline.json`. The bootstrap uses a fixed seed, so the p values reproduce exactly.

## Oil share and US biomass based diesel production

The oil share of product value rose from 32.5 percent in 2014 to 2020 to 44 percent since 2021, and demand for soybean oil as a feedstock for biodiesel and renewable diesel is the usual explanation. This section sets the oil share against US production of those two fuels. The sample ends in 2026-08, so the two partly confirmed months are not in it.

| Sample | Months | Correlation in levels | Oil share with the calendar | Production with the calendar | Correlation after removing a straight line from each | Correlation of 12 month changes |
|---|---|---|---|---|---|---|
| 2011-01 to 2026-08 | 188 | 0.52 | 0.46 | 0.92 | 0.28 | -0.06 |
| 2011-01 to 2020-12 | 120 | -0.54 | -0.59 | 0.90 | -0.02 | 0.16 |
| 2021-01 to 2026-08 | 68 | 0.14 | 0.45 | 0.80 | -0.41 | -0.42 |

![Oil share and biomass based diesel production](output/fig6_biofuel.png)

| Year | Mean oil share (percent) | Production (million gallons per day) | Renewable diesel share of production (percent) |
|---|---|---|---|
| 2011 | 44.6 | 2.82 | 6 |
| 2014 | 30.3 | 3.94 | 11 |
| 2017 | 34.5 | 5.08 | 14 |
| 2020 | 32.9 | 6.42 | 23 |
| 2021 | 43.1 | 7.04 | 34 |
| 2022 | 44.5 | 8.55 | 48 |
| 2023 | 39.7 | 11.77 | 61 |
| 2024 | 39.9 | 13.29 | 66 |
| 2025 | 46.5 | 11.22 | 72 |
| 2026, January to August | 53.5 | 12.99 | 69 |

* **In levels the two move together over the whole sample, and that is most of what there is.** Production was 4.0 times as high in 2025 as in 2011, and the oil share is higher at the end of the sample than at the start. The correlation in levels is 0.52. Production alone has a correlation of 0.92 with the calendar, so any series that ends higher than it starts will correlate with it. With a straight line removed from each series the correlation falls to 0.28.
* **Inside each half of the sample the sign is the other way or close to zero.** From 2011 to 2020 production more than doubled, from 2.82 to 6.42 million gallons a day, while the oil share fell from 44.6 to 32.9 percent; the correlation in levels is -0.54. Since 2021 it is 0.14. The positive number for the whole sample comes from the difference between the two halves: both series are higher after 2021 than before.
* **Changes over 12 months are not related.** The correlation between the change in the oil share and the percent change in production is -0.06 over 176 months. A regression gives -0.018 points of share per one percent of production (Newey-West standard error 0.048, p = 0.71). Since 2021 the correlation is -0.42: the oil share fell 4.8 points in 2023 while production rose 38 percent, and it rose 6.6 points in 2025 while production fell 16 percent.
* **Production growth comes before a lower oil share, not a higher one.** The change in the oil share has a correlation of -0.36 with the change in production six months earlier and 0.01 with the change in production six months later. Year by year, the two moved in the same direction in 9 of 14 years, and production rose in 12 of those 14, so that count says little.
* **What the correlation can show.** The step up in the oil share and the fastest growth in production fall in the same broad period. Production grew 9.7 percent in 2021 and 21 percent in 2022, the two years in which the oil share moved from 33 to 44 percent, and renewable diesel went from 23 percent of production in 2020 to 72 percent in 2025. A story in which biofuel demand lifted the value of oil relative to meal is consistent with that.
* **What it cannot show.** It cannot show that production caused the rise, and the timing within the period does not help the simple version of the story. Four reasons limit what these two series can say. Production counts fuel made from every feedstock, and soybean oil is one of several. The oil share is a ratio of two benchmark prices, so it also moves when meal is cheap or dear. Prices can move on expected demand, for example when a blending mandate or a tax credit is announced, well before the fuel is made. And the direction can run the other way: when soybean oil is expensive, making fuel from it pays less, which would by itself produce the negative correlation in changes seen since 2021. This project does not separate these.
* **The effective sample is small.** 68 months of overlapping 12 month changes are about five and a half independent years, so the -0.42 since 2021 is a description of those years and not an estimate to rely on.

Every number in this section is in `output/biofuel_link.csv`, `output/biofuel_by_year.csv` (all years) or under `biofuel_link` in `output/headline.json`.

## Price volatility of soybeans, corn and wheat by decade

The cost side of the crush margin is the soybean price, and a processor, lender or analyst comparing oilseeds with grains needs to know how much these prices move and whether that has changed. This section measures the volatility of the soybean price next to corn and wheat from the same IMF release. Volatility is the standard deviation of the monthly log change in price, multiplied by the square root of 12 to read as percent a year. Each change is assigned to the decade of the month it ends in. The first and last decades are incomplete: the 1990s start in 1992-02 and the 2020s end in 2026-10.

| Crop | Decade | Months | Volatility (percent a year) | 95 percent interval | First autocorrelation of monthly changes |
|---|---|---|---|---|---|
| Soybeans | 1990s | 95 | 16.1 | 13.4 to 18.4 | 0.17 |
| Soybeans | 2000s | 120 | 24.4 | 19.4 to 29.0 | 0.34 |
| Soybeans | 2010s | 120 | 16.6 | 13.5 to 19.4 | 0.33 |
| Soybeans | 2020s | 82 | 17.3 | 14.4 to 19.4 | 0.23 |
| Corn | 1990s | 95 | 19.0 | 14.3 to 23.9 | 0.33 |
| Corn | 2000s | 120 | 21.9 | 17.4 to 26.5 | 0.24 |
| Corn | 2010s | 120 | 19.6 | 15.5 to 23.1 | 0.24 |
| Corn | 2020s | 82 | 21.2 | 17.8 to 23.8 | 0.27 |
| Wheat | 1990s | 95 | 19.5 | 16.1 to 22.8 | 0.24 |
| Wheat | 2000s | 120 | 25.5 | 19.7 to 30.6 | 0.21 |
| Wheat | 2010s | 120 | 23.9 | 19.6 to 27.5 | 0.21 |
| Wheat | 2020s | 82 | 25.0 | 20.5 to 28.8 | 0.05 |

![Volatility of soybean, corn and wheat prices by decade](output/fig7_crop_volatility.png)

The intervals come from a circular block bootstrap with blocks of 6 months and 2,000 draws.

* **Wheat is the most volatile of the three in every decade, and the gaps are small next to the intervals.** Over the whole sample (417 monthly changes) volatility is 23.6 percent a year for wheat, 20.4 for corn and 19.2 for soybeans. Inside any one decade the intervals of the three crops overlap, so the ranking within a decade is not established.
* **The 2000s were the most volatile decade for all three, and only for soybeans is the difference clear.** Soybean volatility in the 2000s was 1.52 times that of the 1990s (interval 1.17 to 1.99) and fell back in the 2010s to 0.68 times the 2000s (0.52 to 0.91). For corn and wheat every decade to decade ratio has an interval that includes 1. A Brown-Forsythe test of equal variance across the four decades gives p = 0.002 for soybeans, 0.20 for corn and 0.18 for wheat.
* **The 2020s so far are no more volatile than the 2010s on this measure.** The ratio of the 2020s to the 2010s is 1.04 for soybeans, 1.08 for corn and 1.05 for wheat, and each interval includes 1 (the widest is 0.85 to 1.38, for corn). The decade includes 2020 to 2022, years of large price moves, but month to month changes were no larger than in the decade before.
* **The crops move together.** The correlation of monthly changes is 0.62 between soybeans and corn, 0.55 between corn and wheat and 0.48 between soybeans and wheat. The largest monthly rise in both corn and wheat is 2012-07.
* **These numbers understate volatility as a trader would measure it.** The prices are averages over the month. Averaging smooths a series: if the price followed a random walk day by day, the change between two monthly averages would have about two thirds of the variance of the change between two month end prices and a first autocorrelation near 0.25 (Working, 1960). The autocorrelations in the data are 0.29 for soybeans, 0.27 for corn and 0.19 for wheat over the whole sample, close to that. Under the random walk assumption, month end volatility would be about 1.2 times the figures above. That factor is a guide and is not applied to any number here.

Limits of this section. Decades are calendar bins chosen for convenience, and two of the four are incomplete. The prices are nominal. The block length of 6 months is a choice and was not estimated. The Brown-Forsythe test assumes independent observations, and positive autocorrelation makes its p values somewhat too small. Nine ratios are compared without an adjustment for multiple comparisons; the two whose intervals exclude 1 are both soybeans around the 2000s and agree with the variance test. Volatility of monthly changes says nothing about why prices moved.

Every number in this section is in `output/crop_volatility_by_decade.csv`, `output/crop_volatility_ratios.csv` or under `crop_volatility` in `output/headline.json`.

## Limits

* **The last two months are only partly confirmed.** The meal series rises 32.8 percent in 2026-09 and is almost unchanged in 2026-10, which gives margins of 4.60 and 5.01 dollars, the two highest in the sample. Without them the highest is 2.99 (2026-08). The World Bank Pink Sheet shows a 10.1 percent rise in the same month (see the section above), and the IMF revises recent months, so numbers that include these two months are reported next to numbers that do not. A check against a US cash quote (USDA AMS) has not been done.
* **This is not the exchange board crush.** The three IMF benchmarks are monthly averages and the FRED notes do not state that they refer to the same market and delivery month. The margin is an approximation of the margin a processor could lock in.
* **Gross and global.** Processing costs, energy, freight and basis are left out. The main results are in nominal dollars; the section on real terms repeats the period table in 2026-10 dollars with the CPI, which is a consumer price index and not an index of processing costs.
* **Fixed yields.** Actual oil and meal yields vary by crop year and plant.
* **The AR(1), the Dickey-Fuller test and the break test are descriptive.** They do not identify why margins rose after 2021. Demand for soybean oil as a biofuel feedstock is a common explanation. The section on biomass based diesel shows that the oil share and US production are both higher after 2021, and that their changes within the sample are unrelated or move in opposite directions, so the explanation is neither confirmed nor ruled out here. A sharper check would use the quantity of soybean oil used as biofuel feedstock, which the EIA also publishes, and has not been done.

## Files

* `src/crush_margin/data.py`: loads and checks the monthly panel.
* `src/crush_margin/margin.py`: margin, variance shares, AR(1) half life, period summary.
* `src/crush_margin/crosscheck.py`: Pink Sheet parser, gap in monthly changes between two sources, ranking of a month's gap against history.
* `src/crush_margin/real.py`: CPI loader, one month gap fill, conversion of nominal to base month dollars.
* `src/crush_margin/breaks.py`: sup F test for one break in the level at an unknown date, bootstrap p value, bootstrap range for the break month, simulated large sample critical values.
* `src/crush_margin/biofuel.py`: Monthly Energy Review parser, production per day, correlation in levels, detrended and in 12 month changes, change regression, lead and lag correlations.
* `src/crush_margin/volatility.py`: crop price loader, monthly log changes, annualized volatility, circular block bootstrap interval, volatility by decade, Brown-Forsythe test, ratio of two volatilities with an interval.
* `get_eia.py`: downloads the two EIA tables and writes the production extract.
* `get_pink_sheet.py`: builds the Pink Sheet extract from a downloaded workbook.
* `output/monthly_margin.csv`: prices and margin by month. `output/summary_by_period.csv`, `output/yield_sensitivity.csv` and `output/headline.json` hold every number quoted above.
