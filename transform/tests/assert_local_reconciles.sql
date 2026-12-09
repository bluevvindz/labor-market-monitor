-- Local data must add up where the publisher says it does:
--  1. counties sum to their state's unadjusted labor force and unemployed exactly (LAUS builds state
--     totals from its sub-state areas), within 0.5% for labor force and 2% for the smaller unemployed
--     counts (rounding, a county or two published late);
--     Louisiana after Hurricane Katrina (Sep 2005-Dec 2006) is the known exception: BLS estimated the
--     state separately while parishes were displaced;
--  2. the rate in the bulk file matches the same series fetched from the BLS API (source bls) for months
--     at least two months old (the two channels can be a release apart on publication day);
--  3. the rate from summing every state's seasonally adjusted unemployed and labor force stays within
--     0.35 points of the national CPS rate. LAUS controls states to the national survey before seasonal
--     adjustment, so the adjusted sums drift a little (up to 0.26 points since 2015); a mix-up of
--     adjusted and unadjusted series, or a missing state, moves it much more;
--  4. state payroll totals add up to within 1.5% of the national CES total (estimated separately).
-- Checks 2 and 3 need real data from both sources, so offline (fixture) runs skip them.
with cty as (
    select substr(area_code, 1, 2) as fips, month, measure, sum(value) as v
    from {{ ref('stg_laus_county') }} where measure in ('labor_force', 'unemployed') group by 1, 2, 3
), st as (
    select area_code as fips, month, measure, value as v
    from {{ ref('stg_laus_state') }} where seasonal = 'U' and measure in ('labor_force', 'unemployed')
)
select 'county sum vs state' as check_name, st.fips as area, st.month, st.measure, st.v as published, cty.v as ours
from st join cty on cty.fips = st.fips and cty.month = st.month and cty.measure = st.measure
where st.v > 0 and not (st.fips = '22' and st.month between date '2005-09-01' and date '2006-12-01')
  and abs(cty.v / st.v - 1) > case when st.measure = 'labor_force' then 0.005 else 0.02 end
{% if env_var('LMM_GOLDEN', '1') == '1' %}
union all
select 'bulk vs API rate', s.fips, s.month, 'unemployment_rate', a.value, s.unemployment_rate
from {{ ref('fct_local_state_monthly') }} s
join {{ ref('stg_bls') }} a on a.program = 'laus_state' and a.measure = 'unemployment_rate'
                             and a.industry_code = s.fips and a.month = s.month
where s.month < {{ add_months('(select max(month) from ' ~ ref('fct_local_state_monthly') ~ ')', -1) }}
  and abs(a.value - s.unemployment_rate) > 0.05
union all
select 'state sum vs national rate', 'US', s.month, 'unemployment_rate', n.unemployment_rate,
       100 * sum(s.unemployed) / sum(s.labor_force)
from {{ ref('fct_local_state_monthly') }} s
join {{ ref('fct_national_monthly') }} n on n.month = s.month
where s.month >= date '2015-01-01'
group by s.month, n.unemployment_rate
having abs(100 * sum(s.unemployed) / sum(s.labor_force) - n.unemployment_rate) > 0.35
union all
select 'state jobs sum vs national CES', 'US', s.month, 'jobs_k', n.employees_k, sum(s.total_nonfarm)
from {{ ref('fct_local_state_industry_monthly') }} s
join {{ ref('fct_industry_jobs_monthly') }} n on n.industry_code = '00000000' and n.month = s.month
where s.month >= date '2010-01-01' and not (s.month between date '2020-03-01' and date '2021-06-01')
group by s.month, n.employees_k
having abs(sum(s.total_nonfarm) / n.employees_k - 1) > 0.015
{% endif %}
