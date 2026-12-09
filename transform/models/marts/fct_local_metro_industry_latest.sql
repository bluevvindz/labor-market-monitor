-- Jobs by industry for every metro in the newest month (State and Metro Area CES, thousands, NOT
-- seasonally adjusted: most metro industry series exist only unadjusted), with the change from the
-- same month a year earlier and from the same month of 2019 (before the pandemic). One state copy per
-- metro, as in fct_local_metro_monthly.
with v as (
    select area_code as cbsa, state_fips, industry_code, month, value as jobs_k
    from {{ ref('stg_sae') }}
    where seasonal = 'U' and area_code <> '00000'
), pick as (
    select cbsa, state_fips from (
        select cbsa, state_fips, row_number() over (partition by cbsa order by count(*) desc, state_fips) as rn
        from v where industry_code = '00000000' group by cbsa, state_fips) x
    where rn = 1
), latest as (
    select max(month) as month from v
), cur as (
    select v.* from v join pick p on p.cbsa = v.cbsa and p.state_fips = v.state_fips join latest l on v.month = l.month
)
select c.cbsa, c.industry_code, c.month, c.jobs_k,
       100 * ({{ safe_div('c.jobs_k', 'y.jobs_k') }} - 1) as pct_1y,
       100 * ({{ safe_div('c.jobs_k', 'p.jobs_k') }} - 1) as pct_vs_2019
from cur c
left join v y on y.cbsa = c.cbsa and y.state_fips = c.state_fips and y.industry_code = c.industry_code
             and y.month = {{ add_months('c.month', -12) }}
left join v p on p.cbsa = c.cbsa and p.state_fips = c.state_fips and p.industry_code = c.industry_code
             and p.month = cast(cast(2019 as varchar) || '-' || lpad(cast(extract(month from c.month) as varchar), 2, '0') || '-01' as date)
