-- Second-survey check (stands in for the anomaly check, which needs 24 observations per series; this
-- table keeps only 2019 and the quarters since 2023). Each state's private jobs by industry from QCEW
-- (tax records, third month of the quarter) must move like the same industry in State CES (a
-- payroll survey; not seasonally adjusted, same month): year-over-year changes within 10 points, for
-- state industries with at least 50,000 jobs. Mining is left out (CES mining includes logging, QCEW
-- natural resources includes farming). The newest CES months are revised to QCEW at the annual
-- benchmark, so CES's newest year can miss by several points (dry run Dec 9 2026: 43 state
-- industries off by 4-6.3 points, e.g. Montana business services QCEW +4.9% vs CES -1.1%; Virginia
-- information +4.1% vs -4.6%, 8.7 points, likely an employer reclassified into the industry, which QCEW
-- levels show as a change); beyond 10 points means a broken file or a mismatched series. Real data only.
-- A warning, not a gate: one employer reclassified in a normal release can pass 10 points, and that
-- must not block the whole site (the run report still names it).
{{ config(enabled=env_var('LMM_GOLDEN', '1') == '1', severity='warn') }}
with q as (
    select state_fips, industry_code, quarter_start, {{ add_months('quarter_start', 2) }} as month, employment, emp_pct_1y
    from {{ ref('fct_county_industry_quarterly') }}
    where area_type = 'state' and emp_pct_1y is not null and employment >= 50000 and industry_code <> '1011'
),
map as (
    select * from (values ('10', '05000000'), ('1012', '20000000'), ('1013', '30000000'), ('1021', '40000000'),
                          ('1022', '50000000'), ('1023', '55000000'), ('1024', '60000000'), ('1025', '65000000'),
                          ('1026', '70000000'), ('1027', '80000000')) as m (qcew, ces)
),
c as (
    select a.state_fips, a.industry_code, a.month, 100 * (a.value / b.value - 1) as pct_1y
    from {{ ref('stg_sae') }} a
    join {{ ref('stg_sae') }} b on b.state_fips = a.state_fips and b.area_code = a.area_code and b.industry_code = a.industry_code
                                and b.seasonal = a.seasonal and b.month = {{ add_months('a.month', -12) }}
    where a.area_code = '00000' and a.seasonal = 'U' and b.value > 0
)
select q.state_fips, q.industry_code, q.month, q.emp_pct_1y as qcew_pct_1y, c.pct_1y as ces_pct_1y
from q join map on map.qcew = q.industry_code
join c on c.state_fips = q.state_fips and c.industry_code = map.ces and c.month = q.month
where abs(q.emp_pct_1y - c.pct_1y) > 10
