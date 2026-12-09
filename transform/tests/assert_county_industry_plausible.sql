-- County-by-industry values must be plausible:
--  * shares of private jobs between 0 and 1, location quotients non-negative;
--  * year-over-year job changes from levels: states with at least 10,000 jobs in the industry within
--    ±40% (no quarter in the data spans the 2020 shutdowns; dry run Dec 9 2026: New Mexico information
--    -25.6% in 2025 Q1, Hawaii information +23.0% in 2026 Q1, both small sectors moved by a few
--    employers), county swings are checked as a warning in
--    assert_county_industry_swings.sql;
--  * average weekly pay between $100 and $40,000 for cells with at least 1,000 jobs (stock vesting
--    pushes Silicon Valley's information sector past $11,000 a week in some quarters; a small county
--    cell can go far higher from one firm's bonuses, e.g. $72,491 a week in a Virginia county's finance
--    sector, 2023 Q4).
select 'share out of range' as check_name, fips, industry_code, quarter_start, share as value
from {{ ref('fct_county_industry_quarterly') }} where share < 0 or share > 1.0001 or lq < 0
union all
select 'state change out of range', fips, industry_code, quarter_start, emp_pct_1y
from {{ ref('fct_county_industry_quarterly') }}
where area_type = 'state' and least(employment, emp_1y_ago) >= 10000 and abs(emp_pct_1y) > 40
union all
select 'pay out of range', fips, industry_code, quarter_start, avg_wkly_wage
from {{ ref('fct_county_industry_quarterly') }}
where employment >= 1000 and (avg_wkly_wage < 100 or avg_wkly_wage > 40000)
