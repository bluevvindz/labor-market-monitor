-- QCEW over-the-year changes. For the U.S., states and metros with 100,000 jobs or more, a job change
-- beyond +/-15% outside 2020Q2-2022Q1 (the pandemic drop and the year-over-year rebound from it) would be an error; wages
-- beyond +/-35% too (Santa Clara's +19.8% in 2026Q2 came from stock pay and is real). Counties are
-- held to +/-40% for jobs once they have 10,000 jobs.
select area_fips, year, qtr, employment, emp_pct_1y, wage_pct_1y from {{ ref('fct_qcew_areas_quarterly') }}
where ownership = 'total' and employment >= 100000
  and not (year = 2020 and qtr >= 2 or year = 2021 or year = 2022 and qtr = 1)
  and (abs(emp_pct_1y) > 15 or abs(wage_pct_1y) > 35)
union all
select fips, year, qtr, employment, emp_pct_1y, wage_pct_1y from {{ ref('fct_qcew_county_quarterly') }}
where employment >= 10000 and not (year = 2020 and qtr >= 2 or year = 2021 or year = 2022 and qtr = 1)
  and abs(emp_pct_1y) > 40
