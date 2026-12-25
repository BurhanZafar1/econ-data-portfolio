# 17 · Abridged life table, checked against 18 published WHO tables

## The problem

Life expectancy is not measured directly. It is computed from death rates by age with a life table, which follows an imagined group of 100,000 births through those rates and counts the years they live. This project builds that table from death rates in five year age groups, and checks the code two ways: against answers that can be worked out by hand, and against 18 tables published by the World Health Organization.

## Why it matters

A health analyst uses a life table to turn mortality data into life expectancy, to compare places and years, and as the first step in explaining which ages drove a change. Small choices inside the table change the answer, so a table that cannot reproduce a published one is not safe to build on. The next step planned for this project, a decomposition of a change in life expectancy by age, depends on this one being right.

## Data

World Health Organization, Global Health Observatory, GHE life tables. https://www.who.int/data/gho/data/indicators/indicator-details/GHO/gho-ghe-life-tables

Downloaded 2026-12-24 from the GHO OData API (https://ghoapi.azureedge.net/api/, described at https://www.who.int/data/gho/info/gho-odata-api). The API publishes each column of the table as its own indicator, `LIFE_0000000029` to `LIFE_0000000035`.

* `data/raw/who_gho_life_tables.csv` (37 KB): the full tables for the United States, Pakistan and Japan in 2000 and 2019, for females, males and both sexes. That is 18 tables of 19 age groups (under 1, 1 to 4, five year groups to 80 to 84, and 85 and over), with the death rate, the probability of dying, survivors, deaths, person years lived, person years above each age and the expectation of life. Values are kept unrounded, as the API returns them.
* `data/raw/who_gho_infant_all_countries.csv` (21 KB): four numbers from the both sexes table of each of 185 countries in the same two years, enough to work out how WHO treated infant deaths in each country.

`get_data.py` refreshes both files; the API URLs, retrieval date and SHA-256 of each file are in `data/raw/source.json`. The records carried WHO dates of 2024-09-09, 2026-10-01 and 2026-10-02. WHO revises these estimates, so a later download can differ.

These are WHO estimates and not counts from death certificates. For Pakistan, where death registration is incomplete, the death rates themselves are modeled.

## Method in plain words

For each age group the table needs the death rate and one more number: how long, on average, a person who dies in the group lived in it. With those two, the probability of dying in the group is

    probability = width * rate / (1 + (width - years lived by those who die) * rate)

Survivors to each age follow by multiplying the probabilities of surviving each earlier group. The years lived in a group are the full width for those who survive it plus the partial years of those who die in it. Life expectancy at an age is all the years lived above that age divided by the survivors to that age.

The last group, 85 and over, has no upper end, so everyone who reaches it dies in it. The years lived in it are the survivors to 85 times the expectation of life at 85. A user who has only death rates has to get that expectation from the rate, and the usual rule is one over the death rate.

The code is in `src/life_table/table.py` (the table) and `src/life_table/who.py` (the comparison). Notation follows Preston, Heuveline and Guillot (2001), chapter 3.

## Checks

```bash
pip install -r requirements.txt
python run.py        # about 2 seconds
pytest               # 79 tests, about 1 second
```

**By hand.** A table of three age groups is worked out in fractions in the tests and the code matches it. With the same death rate at every age, life expectancy must be one over that rate at every age; the code gives that to 12 digits. Deaths add up to the 100,000 births, and the death rate computed back from the finished table equals the rate that went in.

**Against WHO.** Taking the death rates from each published table and the expectation of life at 85 from the same table, the code rebuilds every other number.

| Quantity | Largest difference over the 18 tables |
|---|---|
| Probability of dying | 4 parts in a million of the published value |
| Survivors out of 100,000 births | 0.0005 of a person |
| Expectation of life, any age | 0.0000003 of a year |

Differences of this size are consistent with the published death rates being rounded to nine decimal places.

## Findings

**1. The published tables use fixed values for the years lived by those who die.** Worked back from the published columns, the value is 1.6 years for ages 1 to 4 and 2.5 years for every five year group in all 18 tables. For infants it is 0.1 of a year in the United States and Japan and 0.3 in Pakistan. Across the both sexes tables of 185 countries, it is 0.1 in 116 countries and 0.3 in 69, and no country has a different value in 2000 than in 2019. The two sets overlap in infant mortality: the infant death rate runs from 0.002 to 0.061 where the value is 0.1 and from 0.006 to 0.139 where it is 0.3. So the value is set by country and cannot be read off the death rate of the table in hand. Using 0.1 for Pakistan in 2019 moves the rebuilt life expectancy at birth 0.03 of a year away from the published one; a test checks that the gap is more than 0.01.

**2. One over the published death rate at 85 and over does not give the published life expectancy at 85.** In every one of the 18 tables the published rate for the open group is lower than deaths over person years in that group of the same table, by 2 to 21 percent. Closing the table with one over the rate therefore overstates life expectancy at 85, by 0.08 of a year (Pakistan, females, 2000) to 2.09 years (Japan, females, 2019).

![Expectation of life at 85, published and from one over the death rate](output/fig1_open_group.png)

**3. The error at birth is small where few people reach 85 and large where many do.** The overstatement at birth is the overstatement at 85 times the share of births who reach 85.

| Table | Published life expectancy at birth | Closed with one over the rate | Difference, years | Share reaching 85 |
|---|---|---|---|---|
| Pakistan, both sexes, 2019 | 66.92 | 66.94 | 0.02 | 18 percent |
| United States, both sexes, 2019 | 78.76 | 79.10 | 0.34 | 44 percent |
| Japan, both sexes, 2019 | 84.23 | 85.20 | 0.96 | 60 percent |
| Japan, females, 2019 | 86.85 | 88.33 | 1.48 | 71 percent |

Over the 18 tables the difference at birth runs from 0.01 to 1.48 years. For this reason `abridged_life_table` takes the expectation of life at the open age as an optional input, and the comparison with WHO uses the published value.

All 18 rows are in `output/reproduction_by_table.csv`, the headline numbers in `output/headline.json`, and one rebuilt table beside the published one in `output/usa_2019_female_rebuilt.csv`.

## Limits

* **The reason for finding 2 is not established here.** A table worked out to a higher open age and then reported with a last group of 85 and over would look like this, but this project did not read a WHO methods document and does not say that is what WHO does. The finding is only that the two published numbers for the open group do not fit the one over the rate rule.
* **Three countries and two years.** The reproduction is shown for 18 tables. The infant values were checked for 185 countries, but only in the both sexes tables and only for 2000 and 2019.
* **Reproducing a table is a check of arithmetic.** It says nothing about the quality of the death rates. The WHO rates for countries without complete death registration are model estimates with uncertainty that the API does not report for these indicators.
* **The fixed values are a convention.** Deaths in a five year group at old ages fall earlier in the group than the midpoint, and infant deaths are concentrated in the first weeks of life. The code accepts any values, and the WHO values are the default only so that WHO tables can be matched.
* **Period tables.** A period life table describes the death rates of one year. It is not a forecast of how long people born that year will live.
* **The comparison takes the death rates from the published table.** It does not start from deaths and population counts, so it does not test how WHO gets from counts to rates.

## References

* Preston, S. H., Heuveline, P. and Guillot, M. (2001). Demography: Measuring and Modeling Population Processes. Blackwell. Chapter 3.
* World Health Organization. Global Health Observatory, GHE life tables. https://www.who.int/data/gho/data/indicators/indicator-details/GHO/gho-ghe-life-tables (data retrieved from the GHO OData API on 2026-12-24).
