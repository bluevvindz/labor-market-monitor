-- QCEW over-the-year changes within what real economies do; this catches parsing and unit errors, not
-- local booms. For the U.S., states and metros with 100,000 jobs or more: jobs within +/-20% outside
-- 2020Q2-2022Q1 (the pandemic drop and the year-over-year rebound from it); Midland, TX grew 16% in
-- 2018 (Permian oil boom) and is real. Wages within +/-35% (Santa Clara's +19.8% in 2026Q2 came from
-- stock pay and is real). Counties with 10,000 jobs or more: jobs within +/-150%. One employer moving
-- its workers' reporting county shows up as a big swing (Bradford County, FL +65% in 2025Q1 with pay
-- -26%); BLS's API changes aren't adjusted for such reclassifications, so counties get a wide bound.
select area_fips, year, qtr, employment, emp_pct_1y, wage_pct_1y from {{ ref('fct_qcew_areas_quarterly') }}
where ownership = 'total' and employment >= 100000
  and not (year = 2020 and qtr >= 2 or year = 2021 or year = 2022 and qtr = 1)
  and (abs(emp_pct_1y) > 20 or abs(wage_pct_1y) > 35)
union all
select fips, year, qtr, employment, emp_pct_1y, wage_pct_1y from {{ ref('fct_qcew_county_quarterly') }}
where employment >= 10000 and not (year = 2020 and qtr >= 2 or year = 2021 or year = 2022 and qtr = 1)
  and abs(emp_pct_1y) > 150
