"""Published values from Moreira and Muir (2017), Table I, Panel A.

Moreira, A., and Muir, T. (2017). Volatility-Managed Portfolios. Journal of Finance
72(4), 1611 to 1644. Values read on 2026-12-28 from the published version on the
first author's page:
https://amoreira2.github.io/alan-moreira.github.io/VolPortfolios_published.pdf

Each column of the panel regresses a volatility managed factor on the original
factor. Alpha and RMSE are in percent a year (monthly returns times 12). Only the six
factors that the French library provides are listed; the paper also reports the
currency carry, ROE, IA and betting against beta factors.
"""

FACTORS = ["Mkt-RF", "SMB", "HML", "Mom", "RMW", "CMA"]

# The paper's observation counts (1,065 months for the factors that start in 1926, 1,060
# for momentum and 621 for RMW and CMA) are met exactly by a sample that ends in 2015-04.
END = "2015-04-30"

TABLE1_PANEL_A = {
    "Mkt-RF": {"alpha": 4.86, "alpha_se": 1.56, "beta": 0.61, "n": 1065, "r2": 0.37, "rmse": 51.39},
    "SMB": {"alpha": -0.58, "alpha_se": 0.91, "beta": 0.62, "n": 1065, "r2": 0.38, "rmse": 30.44},
    "HML": {"alpha": 1.97, "alpha_se": 1.02, "beta": 0.57, "n": 1065, "r2": 0.32, "rmse": 34.92},
    "Mom": {"alpha": 12.51, "alpha_se": 1.71, "beta": 0.47, "n": 1060, "r2": 0.22, "rmse": 50.37},
    "RMW": {"alpha": 2.44, "alpha_se": 0.83, "beta": 0.62, "n": 621, "r2": 0.38, "rmse": 20.16},
    "CMA": {"alpha": 0.38, "alpha_se": 0.67, "beta": 0.68, "n": 621, "r2": 0.46, "rmse": 17.55},
}
