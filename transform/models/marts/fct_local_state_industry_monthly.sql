-- Payroll jobs by industry for every state, monthly since 2000 (State and Metro Area CES, thousands),
-- one row per state and month with a column per supersector. Seasonally adjusted where BLS publishes
-- the series (nearly all state supersectors); otherwise unadjusted, flagged in sa_missing. Sums of
-- state totals differ a little from the national CES total: BLS estimates each state separately.
with v as (
    select state_fips as fips, industry_code, month,
           max(case when seasonal = 'S' then value end) as sa,
           max(case when seasonal = 'U' then value end) as nsa
    from {{ ref('stg_sae') }}
    where area_code = '00000'
    group by 1, 2, 3
), has_sa as (
    select fips, industry_code, count(sa) > 0 as has_sa from v group by 1, 2
), x as (
    select v.fips, v.industry_code, v.month, case when h.has_sa then v.sa else v.nsa end as jobs_k, h.has_sa
    from v join has_sa h on h.fips = v.fips and h.industry_code = v.industry_code
)
select st.fips, st.abbr, st.name as state, x.month,
       max(case when industry_code = '00000000' then jobs_k end) as total_nonfarm,
       max(case when industry_code = '05000000' then jobs_k end) as total_private,
       max(case when industry_code = '10000000' then jobs_k end) as mining_logging,
       max(case when industry_code = '20000000' then jobs_k end) as construction,
       max(case when industry_code = '15000000' then jobs_k end) as mining_logging_construction,
       max(case when industry_code = '30000000' then jobs_k end) as manufacturing,
       max(case when industry_code = '41000000' then jobs_k end) as wholesale_trade,
       max(case when industry_code = '42000000' then jobs_k end) as retail_trade,
       max(case when industry_code = '43000000' then jobs_k end) as transportation_utilities,
       max(case when industry_code = '50000000' then jobs_k end) as information,
       max(case when industry_code = '55000000' then jobs_k end) as financial_activities,
       max(case when industry_code = '60000000' then jobs_k end) as professional_business,
       max(case when industry_code = '65000000' then jobs_k end) as education_health,
       max(case when industry_code = '70000000' then jobs_k end) as leisure_hospitality,
       max(case when industry_code = '80000000' then jobs_k end) as other_services,
       max(case when industry_code = '90000000' then jobs_k end) as government,
       max(case when industry_code = '90910000' then jobs_k end) as federal_government,
       max(case when industry_code = '90920000' then jobs_k end) as state_government,
       max(case when industry_code = '90930000' then jobs_k end) as local_government,
       string_agg(case when not has_sa then industry_code end, ' ') as sa_missing
from x join {{ ref('states') }} st on st.fips = x.fips
group by 1, 2, 3, 4
