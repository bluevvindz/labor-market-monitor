-- County-by-industry values must be plausible:
--  * shares of private jobs between 0 and 1, location quotients non-negative;
--  * our location quotient (industry share of private jobs vs the U.S. share) within 2% of BLS's own,
--    for cells where BLS publishes one and the county has at least 1,000 jobs in the industry (real data
--    only: the fixture's quotients are placeholders);
--  * year-over-year job changes from levels: states within ±20% (no quarter in the data spans the
--    2020 shutdowns), counties with at least 10,000 jobs in the industry within -60%/+150% (one employer
--    moving its reporting county can swing a smaller cell much more; reviewed: such swings are real
--    reclassifications, not errors);
--  * average weekly pay between $100 and $40,000 for cells with at least 100 jobs (stock vesting
--    pushes Silicon Valley's information sector past $11,000 a week in some quarters).
select 'share out of range' as check_name, fips, industry_code, quarter_start, share as value
from {{ ref('fct_county_industry_quarterly') }} where share < 0 or share > 1.0001 or lq < 0
{% if env_var('LMM_GOLDEN', '1') == '1' %}
union all
select 'lq differs from BLS', fips, industry_code, quarter_start, lq / bls_lq
from {{ ref('fct_county_industry_quarterly') }}
where bls_lq > 0 and employment >= 1000 and abs(lq / bls_lq - 1) > 0.02
{% endif %}
union all
select 'state change out of range', fips, industry_code, quarter_start, emp_pct_1y
from {{ ref('fct_county_industry_quarterly') }}
where area_type = 'state' and abs(emp_pct_1y) > 20
union all
select 'county change out of range', fips, industry_code, quarter_start, emp_pct_1y
from {{ ref('fct_county_industry_quarterly') }}
where area_type = 'county' and least(employment, emp_1y_ago) >= 10000 and (emp_pct_1y < -60 or emp_pct_1y > 150)
union all
select 'pay out of range', fips, industry_code, quarter_start, avg_wkly_wage
from {{ ref('fct_county_industry_quarterly') }}
where employment >= 100 and (avg_wkly_wage < 100 or avg_wkly_wage > 40000)
