# 17 · Abridged life table, checked against 18 published WHO tables

## The problem

Life expectancy is not measured directly. It is computed from death rates by age with a life table, which follows an imagined group of 100,000 births through those rates and counts the years they live. This project builds that table from death rates in five year age groups, and checks the code two ways: against answers that can be worked out by hand, and against 18 tables published by the World Health Organization.

## Why it matters

A health analyst uses a life table to turn mortality data into life expectancy, to compare places and years, and as the first step in explaining which ages drove a change. Small choices inside the table change the answer, so a table that cannot reproduce a published one is not safe to build on. The second and third parts of this project, a decomposition by age of the change in life expectancy between 2000 and 2019 and of the gap between the United States and Japan, depend on the table being right.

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

The code is in `src/life_table/table.py` (the table), `src/life_table/who.py` (the comparison) and `src/life_table/arriaga.py` (the decomposition by age, used in the two sections below). Notation follows Preston, Heuveline and Guillot (2001), chapter 3.

## Checks

```bash
pip install -r requirements.txt
python run.py                  # about 2 seconds
python run_decomposition.py    # about 1 second
python run_gap.py              # about 1 second
pytest                         # 135 tests, about 1 second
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

## Which ages changed life expectancy between 2000 and 2019

Life expectancy at birth rose in all three countries between 2000 and 2019. The decomposition of Arriaga (1984) splits that rise into the part due to each age group. For one age group it adds two things: the extra years lived inside the group by those who reach it, and the years lived at later ages by the people who now survive the group. The parts add up to the whole change. `python run_decomposition.py` applies it to the published WHO tables and writes `output/decomposition_by_age.csv`, `output/decomposition_summary.csv` and `output/decomposition_headline.json`.

**Checks.** A case with two age groups is worked out in fractions in the tests and the code matches it. When the death rate changes in one age group only, the whole change is assigned to that group and every other group gets zero. For all nine pairs of WHO tables the parts add up to the published change in life expectancy at birth to within 0.000000001 of a year.

**Findings.** Years of life expectancy at birth gained between 2000 and 2019, both sexes, and the ages they came from:

| Country | 2000 | 2019 | Gain | Under 5 | 5 to 24 | 25 to 44 | 45 to 64 | 65 to 84 | 85 and over |
|---|---|---|---|---|---|---|---|---|---|
| Pakistan | 61.30 | 66.92 | 5.62 | 2.89 | 0.44 | 0.50 | 1.03 | 0.74 | 0.03 |
| United States | 76.66 | 78.76 | 2.10 | 0.16 | 0.11 | -0.09 | 0.44 | 1.34 | 0.13 |
| Japan | 81.32 | 84.23 | 2.91 | 0.16 | 0.12 | 0.25 | 0.78 | 1.44 | 0.16 |

![Contribution of each age group to the change in life expectancy at birth](output/fig2_decomposition.png)

* **Pakistan's gain came from young children.** Ages under 5 account for 2.89 of the 5.62 years, 51 percent, and the first year of life alone for 2.21 years. Ages 65 and over account for 0.76 of a year.
* **The gains in the United States and Japan came from older ages.** Ages 65 and over account for 1.48 of the 2.10 years in the United States, 70 percent, and 1.60 of the 2.91 years in Japan, 55 percent.
* **In the United States ages 25 to 39 took years away.** The WHO death rates at ages 25 to 29 and 30 to 34 were 23 and 24 percent higher in 2019 than in 2000, and at 35 to 39 they were 6 percent higher. Together these three groups lowered life expectancy at birth by 0.14 of a year. No age group lowered it in Pakistan or Japan.
* **Men gained more than women in the United States and Japan, and less in Pakistan.** The gains were 2.48 years for men against 1.85 for women in the United States, 3.65 against 2.28 in Japan, and 5.25 against 5.97 in Pakistan.

**How much the answer depends on a choice in the method.** The decomposition treats 2000 as the starting point. Starting from 2019 and working back gives a somewhat different split of the same total. For a single age group the two differ by at most 0.13 of a year (infants in Pakistan, females: 2.22 years one way and 2.10 the other). For Pakistan, both sexes, the share of ages under 5 is 2.89 years one way and 2.76 the other, and the share of ages 65 to 84 is 0.74 and 0.84. For the United States and Japan the largest difference in the table above is at 85 and over, 0.13 against 0.17 and 0.16 against 0.20. None of the statements above changes. Both versions and their average are in `output/decomposition_by_age.csv`.

## Which ages hold the gap between the United States and Japan

In the 2019 WHO tables life expectancy at birth in Japan is 5.48 years above that of the United States: 5.91 years for women and 4.91 for men. The same decomposition splits that gap by age. `python run_gap.py` writes `output/gap_by_age.csv`, `output/gap_summary.csv` and `output/gap_headline.json`.

Between two years the earlier table is the natural starting point. Between two countries there is none, so the numbers below are the average of the decomposition that starts from the United States and the one that starts from Japan. Both are in the output.

**Checks.** For females, males and both sexes in 2000 and 2019, the parts add up to the published gap to within 0.000000001 of a year in each direction. The WHO death rate of the United States is above Japan's in every age group of all six pairs of tables, and a test checks that every age group therefore adds to the gap. Swapping the two countries changes the sign of every number and nothing else, and a country compared with a copy of itself has no gap.

**Findings.** Years of the gap in life expectancy at birth, Japan minus the United States, and the ages that hold them:

| Year | Sex | United States | Japan | Gap | Under 5 | 5 to 24 | 25 to 44 | 45 to 64 | 65 to 84 | 85 and over | Share below 65 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2019 | Female | 80.94 | 86.85 | 5.91 | 0.28 | 0.16 | 0.64 | 1.48 | 2.52 | 0.84 | 43 percent |
| 2019 | Male | 76.64 | 81.54 | 4.91 | 0.35 | 0.39 | 1.15 | 1.57 | 1.22 | 0.22 | 71 percent |
| 2019 | Both | 78.76 | 84.23 | 5.48 | 0.32 | 0.29 | 0.92 | 1.54 | 1.85 | 0.57 | 56 percent |
| 2000 | Both | 76.66 | 81.32 | 4.66 | 0.32 | 0.27 | 0.56 | 1.18 | 1.86 | 0.48 | 50 percent |

![Contribution of each age group to the gap between Japan and the United States in 2019, by sex](output/fig3_gap_usa_japan.png)

* **The gap sits at different ages for men and women.** For men, 3.46 of the 4.91 years, 71 percent, are held below age 65, and ages 15 to 44 alone hold 1.50 years, about as much as the 1.45 years held at 65 and over. For women, 3.35 of the 5.91 years, 57 percent, are held at 65 and over, against 0.76 of a year at ages 15 to 44.
* **The death rates differ most among young adults.** The United States death rate is 3.3 times Japan's at ages 25 to 29 (3.5 times for men) and at least 2.4 times in every group from 15 to 44, against 1.3 to 1.7 times in the groups from 65 up. These groups still hold less of the gap than their ratios suggest, because few people die at those ages in either country.
* **Infants hold about 0.3 of a year for each sex.** The United States infant death rate is 3.0 times Japan's, and the first year of life holds 0.27 of a year of the gap for girls and 0.32 for boys. Ages 1 to 14 hold 0.07 of a year or less.
* **The gap widened between 2000 and 2019, and almost all of the widening is below age 65.** For both sexes the gap grew by 0.81 of a year. The part held below 65 grew from 2.33 to 3.06 years, by 0.73, split evenly between ages 25 to 44 and 45 to 64. The part held at 65 and over grew from 2.33 to 2.42 years, by 0.08.

**How much the answer depends on the direction.** For a single age group the two directions differ by at most 0.28 of a year (women aged 85 and over: 0.70 starting from the United States and 0.98 starting from Japan). The share of the men's gap held below 65 is 72 percent one way and 69 the other, and of the women's gap 45 and 41. Two finer comparisons do depend on the direction and are not claimed above. For men, ages 15 to 44 hold more than ages 65 and over starting from the United States (1.55 against 1.37 years) and less starting from Japan (1.46 against 1.52). For women, the largest single group is 75 to 79 one way and 85 and over the other. The other statements above hold in both directions.

## Limits

* **The reason for finding 2 is not established here.** A table worked out to a higher open age and then reported with a last group of 85 and over would look like this, but this project did not read a WHO methods document and does not say that is what WHO does. The finding is only that the two published numbers for the open group do not fit the one over the rate rule.
* **The decomposition says which ages, not why.** It assigns the change in life expectancy to age groups. It does not identify causes of death, and it does not show what happened in the years between 2000 and 2019 or after 2019. For Pakistan the death rates in both years are WHO model estimates, so the age pattern of the gain is an estimate too, and its uncertainty is not reported here.
* **The gap between two countries is described, not explained.** The comparison uses WHO estimates for one year, 2019, before the pandemic, and for 2000. The split by age says nothing about causes of death, and the difference between men and women is a difference in where the gap sits, not a finding about why.
* **Five year age groups.** A change that differs within a group, such as between the first month and the rest of the first year, is not visible.
* **Three countries and two years.** The reproduction is shown for 18 tables. The infant values were checked for 185 countries, but only in the both sexes tables and only for 2000 and 2019.
* **Reproducing a table is a check of arithmetic.** It says nothing about the quality of the death rates. The WHO rates for countries without complete death registration are model estimates with uncertainty that the API does not report for these indicators.
* **The fixed values are a convention.** Deaths in a five year group at old ages fall earlier in the group than the midpoint, and infant deaths are concentrated in the first weeks of life. The code accepts any values, and the WHO values are the default only so that WHO tables can be matched.
* **Period tables.** A period life table describes the death rates of one year. It is not a forecast of how long people born that year will live.
* **The comparison takes the death rates from the published table.** It does not start from deaths and population counts, so it does not test how WHO gets from counts to rates.

## References

* Arriaga, E. E. (1984). Measuring and explaining the change in life expectancies. Demography 21(1), 83 to 96.
* Preston, S. H., Heuveline, P. and Guillot, M. (2001). Demography: Measuring and Modeling Population Processes. Blackwell. Chapter 3. The decomposition by age is described in the same chapter.
* World Health Organization. Global Health Observatory, GHE life tables. https://www.who.int/data/gho/data/indicators/indicator-details/GHO/gho-ghe-life-tables (data retrieved from the GHO OData API on 2026-12-24).
