# 16 · Event study of stock returns: the tools, checked on simulated data

## The problem

When a company announces earnings, a merger or a recall, its share price moves. An event study asks how much of the move is due to the news and not to the market as a whole that day, and whether the average move across many such announcements is different from zero.

This folder is step one of the project: the functions, with known answer tests, and a simulation that shows how the three usual tests behave when the right answer is known. It contains no market data and no finding about any real company. Step two will apply the functions to dated public announcements.

## Why it matters

Event studies are the standard way to measure the price effect of news in asset management research, in securities litigation and in merger analysis. The arithmetic is short, but the standard error is easy to get wrong, and the choice of test changes the answer when the news itself makes returns more volatile, which it usually does.

## Data

None. Every return in `run.py` and in the tests is drawn from a random number generator with a fixed seed. The simulated market return is normal with a daily mean of 0.04 percent and a standard deviation of 1 percent. Each simulated stock has a beta drawn evenly between 0.5 and 1.5 and a daily residual standard deviation drawn evenly between 1 and 3 percent.

## Method

For each event:

1. Fit the market model, stock return = alpha + beta × market return + residual, by least squares on the 250 trading days that end 10 days before the event window. The 10 day gap keeps any leak of the news out of the fit.
2. The abnormal return on each day of the event window is the stock return less alpha less beta times the market return. The cumulative abnormal return (CAR) is their sum. The window here is the day before the event to the day after, three days.
3. The variance of the CAR is the residual variance times [L + L²/n + (sum of the event window market returns less the estimation mean)² / (sum of squared deviations of the market return in the estimation window)], where L is the days in the event window and n the days in the estimation window. The first term is the noise in the stock itself. The other two are the error in alpha and beta, which every day in the window shares. This is equation 4.4.13 of Campbell, Lo and MacKinlay (1997) for a sum.

Across events, three tests of whether the mean CAR is zero:

* **Cross sectional t.** The mean CAR over its own standard error across events.
* **Patell (1976).** Divide each CAR by its own standard error from step 3 and add up the standardized values. A noisy stock then counts for less. The test assumes the event does not change the variance of returns.
* **BMP (Boehmer, Musumeci and Poulsen, 1991).** The same standardized values, but their spread is measured across events inside the event window, so a rise in variance at the event is allowed for.

## Result on simulated data

Share of 2,000 simulated studies, each of 50 independent events, in which the test rejects a zero mean at the 5 percent level, two sided. Produced by `run.py` with seed 20261222.

| Scenario | Cross sectional t | Patell | BMP |
|---|---|---|---|
| No effect, variance unchanged | 5.6 | 5.4 | 5.4 |
| No effect, variance doubles in the event window | 5.1 | 17.6 | 5.6 |
| 1 percent effect on the event day, variance unchanged | 48.6 | 61.7 | 58.9 |
| 1 percent effect on the event day, variance doubles | 27.8 | 58.2 | 33.5 |

The Monte Carlo standard error is 0.5 point on the rates near 5 percent and 1.1 points on the rates near 50 percent. The full table is in `output/rejection_rates.csv`.

![Rejection rates](output/fig1_rejection_rates.png)

What the simulation shows:

* With no effect and no change in variance, all three tests reject in 5 to 6 percent of studies, as they should.
* When the event doubles the residual variance and there is still no effect, the Patell test rejects in 17.6 percent of studies, more than three times the 5 percent it claims. The other two stay near 5 percent. This is the result Boehmer, Musumeci and Poulsen reported in 1991, reproduced here on drawn data.
* When there is a real 1 percent effect and no change in variance, standardizing helps: BMP finds it in 58.9 percent of studies against 48.6 for the cross sectional t, because quiet stocks carry more information and get more weight.
* The 58.2 percent for Patell in the last row is not usable power, since the same test rejects 17.6 percent of the time in that setting when nothing happened.

So step two will report the BMP test as the main one and the cross sectional t beside it.

## Limits

* These are simulated normal returns that are independent from day to day and from stock to stock. Real daily returns have fat tails, volatility that clusters and, for small stocks, days without a trade. The 5 percent sizes above are not evidence about real data.
* All three tests assume the events are independent. Events on the same calendar day share the market's surprise that day, and the tests reject too often for them. Kolari and Pynnönen (2010) give a correction; it is not implemented here.
* The market model has one factor. Nothing here adjusts for size, value or industry.
* A 1 percent effect and a doubling of variance are illustrative choices, not estimates.
* The simulated effect is the same for every stock. An effect that differs across stocks is itself a source of extra variance in the event window.

## Run

```bash
pip install -r requirements.txt
python run.py   # about one minute; writes output/rejection_rates.csv and output/fig1_rejection_rates.png
pytest          # 15 tests
```

## Files

* `src/event_study/market_model.py`: `fit_market_model`, `abnormal_returns`, `car_variance`, `event_test`, and `windows`, which turns an event position into the estimation and event slices.
* `src/event_study/tests_across_events.py`: `cross_sectional_t`, `patell_z`, `bmp_t`.
* `src/event_study/simulate.py`: the simulated events and the rejection rate loop.
* `tests/`: hand worked examples for the fit, the CAR and each test statistic; the fit and the one day prediction error against statsmodels; the CAR variance against the matrix formula; the cross sectional t against scipy; and seeded checks that the tests have the right size, and that Patell does not when variance rises.

## References

* Boehmer, E., Musumeci, J. and Poulsen, A. (1991). Event-study methodology under conditions of event-induced variance. Journal of Financial Economics 30(2), 253 to 272.
* Campbell, J., Lo, A. and MacKinlay, A. C. (1997). The Econometrics of Financial Markets. Princeton University Press. Chapter 4.
* Kolari, J. and Pynnönen, S. (2010). Event study testing with cross-sectional correlation of abnormal returns. Review of Financial Studies 23(11), 3996 to 4025.
* MacKinlay, A. C. (1997). Event studies in economics and finance. Journal of Economic Literature 35(1), 13 to 39.
* Patell, J. (1976). Corporate forecasts of earnings per share and stock price behavior: empirical tests. Journal of Accounting Research 14(2), 246 to 276.
