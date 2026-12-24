# Roadmap

Small next steps for this repository, one at a time. Each step is a finished unit: code that runs, tests that pass, and a written finding with its limits. Only public data from primary sources, with the source URL and retrieval date recorded. Larger project ideas are in `.pipeline/BACKLOG.md`, `.pipeline/BACKLOG_HEALTH.md` and `.pipeline/BACKLOG_PAPERS.md`; this file breaks the nearest ones into steps.

Started 2026-12-08.

## Food and agribusiness finance

- [x] 1. Project 14: monthly soybean crush margin from IMF benchmark prices on FRED, with yield sensitivity, variance shares and persistence (2026-12-08).
- [x] 2. Project 14: check the 2026-09 and 2026-10 soybean meal values against a second public source (USDA AMS or World Bank Pink Sheet) and record the result in the README (2026-12-09, World Bank Pink Sheet: direction confirmed, size not).
- [x] 3. Project 14: express the margin in real terms with CPI (`CPIAUCSL`) and repeat the period table (2026-12-10: no real trend from 1992 to 2020; the mean since 2021 is 1.61 times the earlier mean in real dollars against 2.46 times in nominal dollars).
- [x] 4. Project 14: test for a break in the margin level with an unknown date (sup F test) and report the estimated date with its limits (2026-12-11: best single break in 2021-06 or 2021-07; wild bootstrap p = 0.03 for the nominal margin through 2026-08 and 0.13 for the real margin, so not established in real terms; the date sits on the edge of the test window).
- [x] 5. Project 14: relate the oil share of product value to US biomass based diesel production (EIA public data) and state plainly what the correlation can and cannot show (2026-12-12: correlation 0.52 in levels over 2011-01 to 2026-08, 0.28 with a straight line removed from each series and -0.06 in 12 month changes; both are higher after 2021 but their changes are unrelated, so the biofuel explanation is neither confirmed nor ruled out).
- [x] 6. Project 14: add corn, wheat and soybean price volatility by decade from the same IMF release, one table and one chart (2026-12-13: wheat is the most volatile in every decade at 23.6 percent a year over the whole sample, against 20.4 for corn and 19.2 for soybeans; the 2000s were the most volatile decade for all three but the difference is clear only for soybeans; the 2020s are no more volatile than the 2010s; monthly averages understate month end volatility).
- [x] 7. New project: farm to retail price spread for one food (USDA ERS price spreads data), with a pass through regression in the style of project 07 (2026-12-14, project 15, Choice beef: the farm share fell from 64 percent in the 1970s to 46 percent in the 2000s with no trend since; a 10 percent change in the farm value moves the retail value about 6 percent within seven months in either direction; before 2000 rises reached retail faster than falls but the gap closed by six months, and since 2000 that timing gap is gone).
- [ ] 8. New project: comparable company table for public US food processors from SEC company facts (revenue, operating margin, return on invested capital, EV to EBITDA inputs). Needs SEC EDGAR access, see the note below.
- [ ] 9. New project: discounted cash flow valuation of one public oilseed processor from SEC filings, with the crush margin from project 14 as the margin driver and a sensitivity table. Needs SEC EDGAR access.
- [ ] 10. Link project 14 margins to reported segment operating profit of a public processor, quarter by quarter. Needs SEC EDGAR access.
- [ ] 29. Project 14: repeat the biofuel comparison with the quantity of soybean oil used as biofuel feedstock (EIA Monthly Biofuels Capacity and Feedstocks Update) in place of total production.
- [x] 30. Project 15: express the beef spreads in real cents with the CPI, reusing the fill for the missing 2025-10 value from project 14, and repeat the period table (2026-12-16: in 2026-11 cents the retail value since 2020 is 0.98 times its 1970s mean while the net farm value is 0.70 times; the wholesale to retail spread rose in every period, from 226 to 399 real cents, by about as much as the farm value fell).
- [x] 31. Project 15: repeat the shares and the pass through regression for pork from the same ERS historical file and compare with beef (2026-12-17: the pork farm share fell from 54 percent in the 1970s to 23 percent since 2020, against 64 to 45 for beef, and has not recovered as beef has; a 10 percent change in the farm value moves the pork retail value about 3 percent within seven months against 6 for beef; in cents the pork pass through was near one for one before 2000 and is 0.5 to 0.7 since; rises reach the store faster than falls in both).
- [x] 32. Project 15: express the pork values and spreads in real cents with the CPI and set the real wholesale to retail spread beside the beef one (2026-12-18: in 2026-11 cents the pork retail value since 2020 is 0.73 times its 1970s mean and the net farm value 0.31 times, against 0.98 and 0.70 for beef; the wholesale to retail spread rose 186 real cents for pork and 174 for beef, and the pork spread is below the beef one in five of six periods; the split between the two pork spreads in the 1970s is less certain than their sum).
- [x] 33. Project 15: read the ERS Meat Price Spreads documentation on how the pork wholesale value was built before and after the late 1970s, and record in the README whether the fall in the pork farm to wholesale spread between 1977 and 1982 is a change in the series or in the market. (2026-12-19: the ERS documentation and the 2004 ERS report by Hahn do not say whether the pork wholesale composite changed in the 1970s; 60 percent of the real fall is the price level, the nominal spread fell 26 percent, and the best single move takes 83 months, so it is not one break; the ERS file prints pork with one decimal through 1978-12 and four or more from 1979-01, where the spread makes its largest one month fall, which could account for a third of the fall at most and coincides with a jump in beef, which has no seam there.)
- [ ] 34. Project 15: check the 22.6 percent rise in the ERS pork gross farm value in 1979-01 against the monthly hog prices USDA reported at the time (NASS prices received, or the ERS Livestock and Meat Statistics bulletins), to see whether the conversion from hog price to farm value changed where the file changes from one decimal to several.

## Finance and valuation

- [x] 11. Project 07: add a short note comparing the regression betas with the cycle betas when the lag length is 3, 6 and 9, using the existing output files (2026-12-20: the up betas move at most 0.017 across the lag lengths and stay within 0.028 of the 2022-2023 cycle betas; the 12-month CD down beta is 0.21, 0.24 and 0.17 with standard errors of 0.09 to 0.17, so it cannot be told apart from either cycle beta of the 2024-2025 cuts; the savings asymmetry has p = 0.04 with three lags and 0.76 with nine, so the main sample does not show that rates rise faster than they fall).
- [x] 12. Backlog 08: event study of stock returns. Step one, market model and abnormal return functions with known answer tests on simulated data (2026-12-22, project 16, simulated data only: with no effect all three tests reject in 5 to 6 percent of 2,000 simulated studies; when the event doubles the variance the Patell test rejects in 17.6 percent and the cross sectional t and BMP tests stay near 5; with a 1 percent effect and no change in variance BMP rejects in 58.9 percent against 48.6 for the cross sectional t; events on a shared date are not handled).
- [ ] 13. Backlog 08: step two, apply to a set of dated public announcements with daily returns from a public source, with inference. Report the BMP test first and the cross sectional t beside it, and check for events that share a date.
- [x] 14. Papers queue 5: deflated Sharpe ratio as a small shared module with known answer tests, then point projects 10 and 12 at it (2026-12-23, `shared/`, no market data: the module reproduces the worked example in Bailey and Lopez de Prado (2014), a deflated ratio of 0.9004 at 100 trials and 0.9505 at 46; the standard error that assumes normal returns is 23 percent too small for simulated returns with skewness -2 and kurtosis 9; the best of 50 useless strategies passes a plain test in 91 percent of 200 simulated studies and the deflated ratio in none, so the method is conservative there; projects 10 and 12 give the same deflated ratios as before; trials are assumed independent and returns uncorrelated over time).
- [ ] 35. Shared module: estimate the number of independent trials from the correlation of the trial returns, after reading how Bailey and Lopez de Prado (2014) treat dependent trials, with a simulation check, and report the deflated ratios of projects 10 and 12 at that count beside the current ones.
- [ ] 15. Papers queue 12: volatility managed portfolios on Ken French factors, replication table first.
- [ ] 16. Backlog 06: credit scorecard. Step one, weight of evidence binning function with tests.
- [ ] 17. Backlog 15: inflation nowcast. Step one, data pull from FRED and an out of sample benchmark (random walk and AR).

## Health data

- [ ] 18. Health backlog H7: health spending growth decomposition from World Bank WDI indicators, one country group, with the identity checked to the cent.
- [ ] 19. Health backlog H4: abridged life table function with known answer tests against a published table.
- [ ] 20. Health backlog H4: Arriaga decomposition of a change in life expectancy between two years.
- [ ] 21. Health backlog H11: Pakistan and South Asia NCD indicators from the World Bank API, one comparison table and chart.
- [ ] 22. Project 06: add a table of hypertension prevalence by sex with confidence intervals from the existing output files.

## Tests, documentation and cleanup

- [ ] 23. Add a root level script that runs every project's test suite and prints one line per project.
- [ ] 24. Add a GitHub Actions workflow that runs the test suites of the projects whose data is committed.
- [ ] 25. Check every project README for a data retrieval date and source URL; add any that are missing.
- [ ] 26. Project 12: document in the README which tests are skipped until `get_data.py` has downloaded the AQR files, and why.
- [ ] 27. Add a one paragraph plain language summary to the top of each project README that lacks one.
- [ ] 28. Review `.pipeline/BACKLOG.md` numbering against the project folders and mark what has been built.

## Notes

* The journal text of Bailey and Lopez de Prado (2014) was not reachable from the automated environment on 2026-12-23; the worked example's inputs and results were read from a published walk through (`interactiveml.org/blog/deflated-sharpe-ratio`) and reproduced by the code. AQR's time series momentum files downloaded with `get_data.py aqr` in project 12 that day.

* FRED returned HTTP 403 (access denied) to nearly every request from the automated environment on 2026-12-20, with curl and with Python's urllib, so step 34 was not attempted that day. The BLS producer price index for slaughter hogs (`WPU0132` on FRED) is a candidate series for it, not yet downloaded or checked.
* FRED (`fred.stlouisfed.org/graph/fredgraph.csv`) was reachable with Python's urllib on 2026-12-16; `CPIAUCSL` then ran through 2026-11 with 2025-10 still blank.
* SEC EDGAR (`data.sec.gov`) returned HTTP 403 from the automated environment on 2026-12-08. The SEC asks every client to send a contact address in its request header. Steps 8 to 10 wait until a contact address is provided for that purpose, or the filings are downloaded by hand into the project's `data/raw/` folder.
* FRED, the World Bank API and USDA sites were reachable on 2026-12-08.
* The World Bank Pink Sheet workbook downloaded with curl on 2026-12-09 but its file server returned HTTP 403 to Python's urllib, so `get_pink_sheet.py` in project 14 reads a workbook downloaded by hand.
* EIA Monthly Energy Review CSV tables (`www.eia.gov/totalenergy/data/browser/csv.php`) were reachable with Python's urllib on 2026-12-12 and need no API key.
* The IMF benchmark prices on FRED are monthly averages. Changes in averages are smoother than changes in month end prices and are positively autocorrelated (Working, 1960), so volatility from these series is understated; project 14 `src/crush_margin/volatility.py` documents and tests the effect.
* USDA ERS files (`www.ers.usda.gov/media/...`) were reachable on 2026-12-14 and 2026-12-17 with Python's urllib when the request carries a browser style user agent. The ERS Price Spreads from Farm to Consumer files are annual, so the monthly pass through work in project 15 uses the ERS Meat Price Spreads files.
* The ERS documentation page and the ERS publication PDFs (`www.ers.usda.gov/media/...pdf`) downloaded with curl and a browser style user agent on 2026-12-19.
* FRED `CPIAUCSL` has no value for 2025-10 (downloaded 2026-12-10). Any project that deflates monthly data across that month has to fill it and say so; project 14 has a tested helper in `src/crush_margin/real.py`.
