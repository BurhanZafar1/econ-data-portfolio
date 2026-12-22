# 16 · Event study of stock returns: market model and tests, checked on simulated data

## The problem

An event study asks how much a stock moved on an announcement beyond what the market's move that day would explain, and whether that extra move is larger than ordinary noise. The answer depends on a short chain of calculations that are easy to get slightly wrong: the market model, the abnormal return, its variance, and the test across many events. This project builds those functions and checks each one against an answer known in advance.

This is step one of two. It uses simulated returns only, so there is no finding about any real company or announcement here. Step two (roadmap item 13) applies the same functions to dated public announcements with daily returns from a public source.

## Why it matters

Event studies are used to measure the price effect of earnings, mergers, regulation and litigation news, and to estimate damages in securities cases. A test that rejects too often turns noise into a reported effect. The two checks below show how often that happens with common shortcuts, in a setting where the true effect is known to be zero.

## Data

None is downloaded. `src/event_study/simulate.py` draws market returns as independent normal values (mean 0.04 percent a day, standard deviation 1 percent) and builds each stock from the market model with its own alpha, a beta between 0.5 and 1.5 and independent normal errors with a standard deviation between 1 and 3 percent a day. An event adds a fixed abnormal return on the event day and can raise the variance of the error in the event window. The seed is fixed in `run.py`, so every number below is reproduced exactly by `python run.py`.

## Method in plain words

1. **Market model.** Regress the stock's daily return on the market's daily return over an estimation window that ends before the event. This gives alpha, beta and the variance of the residual.
2. **Abnormal return.** On each day of the event window, the stock's return less alpha less beta times the market return. The cumulative abnormal return (CAR) is the sum over the window.
3. **Variance of the CAR.** Alpha and beta are estimates, so every abnormal return in the window shares their sampling error. The exact variance (Campbell, Lo and MacKinlay, 1997, The Econometrics of Financial Markets, section 4.4) is the residual variance times `L + L²/T + (sum of market deviations)²/S`, where `L` is the number of event days, `T` the number of estimation days and `S` the sum of squared deviations of the market return in the estimation window. The common shortcut keeps only the first term, `L`.
4. **One event.** The CAR divided by its standard deviation is compared with a Student t distribution with `T - 2` degrees of freedom.
5. **Many events.** Three tests that the average CAR is zero: the cross sectional t test on the CARs, the Patell (1976) test on CARs standardized by their estimation window standard deviation, and the Boehmer, Musumeci and Poulsen (1991) test, which standardizes the same way but takes the spread from the event window.

The code is in `src/event_study/market_model.py` and `src/event_study/cross_section.py`. It uses NumPy and SciPy only.

## What the simulation shows

### One event, no true effect

Share of 20,000 simulated events in which the test rejects at the 5 percent level. A correct test rejects 5 percent of the time. The Monte Carlo standard error is 0.3 percentage points or less.

| Estimation days | Event days | Exact variance | Shortcut `L` times residual variance |
|---|---|---|---|
| 30 | 3 | 4.9 | 6.6 |
| 30 | 41 | 5.0 | 20.1 |
| 60 | 21 | 5.0 | 9.2 |
| 120 | 3 | 4.9 | 5.2 |
| 120 | 21 | 4.8 | 6.8 |
| 120 | 41 | 5.2 | 9.3 |
| 250 | 3 | 4.9 | 5.0 |
| 250 | 41 | 4.8 | 6.9 |

The full grid of 16 cells is in `output/single_event_size.csv`.

* With the exact variance the rejection rate is between 4.7 and 5.2 percent in all 16 cells, which is within simulation noise of 5 percent.
* The shortcut is harmless for a three day window after 120 or 250 estimation days (5.2 and 5.0 percent). It is not harmless for long windows: with 120 estimation days and a 41 day window it rejects 9.3 percent of the time, and with 30 estimation days and a 41 day window 20.1 percent.
* The reason is the `L²/T` term. The error in alpha is the same on every event day, so it adds up across the window instead of averaging out.

![Rejection rate of the single event test](output/fig1_single_event_size.png)

### Average over 50 events, three day window, 120 estimation days

Share of 2,000 simulated studies in which each test rejects at the 5 percent level. The Monte Carlo standard error is 1.1 percentage points or less. In the two rows where the variance rises, the event multiplies each stock's error variance in the event window by a different random factor that averages two.

| Scenario | Cross sectional t | Patell | BMP |
|---|---|---|---|
| No effect, variance unchanged | 4.8 | 4.8 | 5.1 |
| No effect, variance doubles on average | 4.9 | 16.5 | 5.4 |
| 1 percent effect on the event day, variance unchanged | 49.1 | 60.4 | 58.4 |
| 1 percent effect on the event day, variance doubles on average | 27.8 | 57.0 | 33.5 |

* When the event leaves the variance alone, all three tests reject about 5 percent of the time with no effect. Standardizing helps find a real effect: Patell and BMP detect the 1 percent effect in 60 and 58 percent of studies against 49 percent for the cross sectional t test, because they give less weight to noisy stocks.
* When the event raises the variance, the Patell test rejects 16.5 percent of the time with no effect at all. It measures noise before the event and the noise at the event is larger. Its 57.0 percent in the last row is therefore not evidence of power and should not be compared with the other two.
* The cross sectional t test and the BMP test stay close to 5 percent in that case, and BMP keeps a power advantage (33.5 against 27.8 percent).
* The average CAR across studies is 1.01 and 0.99 percent in the two rows with a 1 percent effect, so the estimate itself is not biased by any of this. Only the tests differ.

![Rejection rates of the three tests of the average](output/fig2_average_tests.png)

## Limits

* The returns are simulated with independent normal errors. Real daily returns have fatter tails, volatility that changes over time and thin trading in small stocks, and the exact t distribution used here does not hold for them. The size results are a check that the formulas are coded correctly, not a claim about how the tests behave on real data.
* The events are independent of each other. When many firms share one event date their abnormal returns are correlated and all three tests of the average reject too often. Nothing here corrects for that (the usual remedies are a calendar time portfolio or the adjustment of Kolari and Pynnönen, 2010).
* The benchmark is the market model only. There is no market adjusted, mean adjusted or multi factor benchmark, and no nonparametric test (rank or sign).
* The Patell statistic here is standardized at the level of the CAR with the full covariance of the abnormal returns. Patell's original paper standardizes each day and adds the days up, which differs slightly for windows longer than one day.
* The numbers above are for one design (50 events, 120 estimation days, three event days, one size of effect and one form of variance increase). Other designs give other rejection rates.

## How to run

```bash
pip install -r requirements.txt
python run.py   # about one minute, writes output/
pytest          # 26 tests
```

## Tests

`tests/test_market_model.py` checks the fit against a four point example worked by hand and against NumPy least squares, the closed form covariance against the matrix formula, that an abnormal return added to one day comes back exactly, and the window arithmetic. `tests/test_cross_section.py` checks the three tests against hand worked numbers and SciPy. `tests/test_simulation.py` checks on fresh simulated data that each test rejects about 5 percent of the time with no effect, finds a 2 percent effect, and that the shortcut variance rejects too often when the estimation window is short.

## References

* Boehmer, E., Musumeci, J. and Poulsen, A. (1991). Event-study methodology under conditions of event-induced variance. Journal of Financial Economics 30(2), 253 to 272.
* Campbell, J., Lo, A. and MacKinlay, A. C. (1997). The Econometrics of Financial Markets. Princeton University Press, chapter 4.
* Kolari, J. and Pynnönen, S. (2010). Event study testing with cross-sectional correlation of abnormal returns. Review of Financial Studies 23(11), 3996 to 4025.
* MacKinlay, A. C. (1997). Event studies in economics and finance. Journal of Economic Literature 35(1), 13 to 39.
* Patell, J. (1976). Corporate forecasts of earnings per share and stock price behavior: empirical tests. Journal of Accounting Research 14(2), 246 to 276.
