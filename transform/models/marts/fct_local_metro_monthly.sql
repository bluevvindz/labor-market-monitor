-- Every metropolitan statistical area, monthly since 2000: unemployment rate and labor force (LAUS)
-- and payroll jobs (State and Metro Area CES, total nonfarm). LAUS metro estimates are NOT seasonally
-- adjusted, so the rate is compared with the same month a year earlier and with the metro's own
-- 2017-19 average for that calendar month, never with last month. Jobs use BLS's seasonally adjusted
-- series where it publishes one (jobs_sa true); the change over a year is computed on the unadjusted
-- series either way. LAUS uses metro (CBSA) codes; SAE lists the same metro under one state code.
with l as (
    select area_code as cbsa, month,
           max(case when measure = 'unemployment_rate' then value end) as unemployment_rate,
           max(case when measure = 'labor_force' then value end) as labor_force,
           max(case when measure = 'unemployed' then value end) as unemployed,
           max(case when measure = 'unemployment_rate' and preliminary = 'True' then 1 else 0 end) as preliminary
    from {{ ref('stg_laus_metro') }}
    group by 1, 2
), names as (
    select area_code as cbsa, max(area_name) as metro from {{ ref('stg_laus_areas') }} where area_type = 'metro' group by 1
), j as (
    -- one state copy per metro: the state code that carries the most months of the unadjusted total
    select area_code as cbsa, state_fips, month,
           max(case when seasonal = 'S' then value end) as jobs_sa_k,
           max(case when seasonal = 'U' then value end) as jobs_nsa_k
    from {{ ref('stg_sae') }}
    where industry_code = '00000000' and area_code <> '00000'
    group by 1, 2, 3
), pick as (
    select cbsa, state_fips from (
        select cbsa, state_fips, row_number() over (partition by cbsa order by count(jobs_nsa_k) desc, state_fips) as rn
        from j group by cbsa, state_fips) x
    where rn = 1
), jobs as (
    -- adjusted or unadjusted is decided once per metro, never month by month
    select j.cbsa, j.month, j.jobs_sa_k, j.jobs_nsa_k,
           count(j.jobs_sa_k) over (partition by j.cbsa) > 0 as has_sa
    from j join pick p on p.cbsa = j.cbsa and p.state_fips = j.state_fips
), norm as (
    select cbsa, extract(month from month) as cal_month, avg(unemployment_rate) as ur_2017_19
    from l where month between date '2017-01-01' and date '2019-12-01'
    group by 1, 2 having count(unemployment_rate) = 3
), keys as (
    select cbsa, month from l union select cbsa, month from jobs where cbsa in (select cbsa from l)
)
select k.cbsa, k.month,
       l.unemployment_rate, l.labor_force, l.unemployed,
       ly.unemployment_rate as ur_year_ago,
       nm.ur_2017_19 as ur_2017_19_same_month,
       case when jb.has_sa then jb.jobs_sa_k else jb.jobs_nsa_k end as jobs_k,
       coalesce(jb.has_sa, false) as jobs_sa,
       jb.jobs_nsa_k,
       100 * ({{ safe_div('jb.jobs_nsa_k', 'jy.jobs_nsa_k') }} - 1) as jobs_pct_1y,
       coalesce(l.preliminary, 0) = 1 as preliminary
from keys k
join names n on n.cbsa = k.cbsa
left join l on l.cbsa = k.cbsa and l.month = k.month
left join l ly on ly.cbsa = k.cbsa and ly.month = {{ add_months('k.month', -12) }}
left join norm nm on nm.cbsa = k.cbsa and nm.cal_month = extract(month from k.month)
left join jobs jb on jb.cbsa = k.cbsa and jb.month = k.month
left join jobs jy on jy.cbsa = k.cbsa and jy.month = {{ add_months('k.month', -12) }}
