-- State and metro payroll jobs (total nonfarm, 100,000+ jobs): outside the pandemic swing
-- (Mar 2020-Jun 2022 for 12-month changes, which reach back a year) a 12-month change beyond +/-12%,
-- or a one-month move in a seasonally adjusted state total beyond +/-4%, would be an error. Hurricane
-- Katrina (Louisiana and the Gulf Coast metros, Sep 2005-2007) is the one real state exception since
-- 2000. Metros under 250,000 jobs get +/-25%: one industry can move them that much (Elkhart's RV
-- plants fell 22% in 2008-09, Midland's oil jobs rose 17% in 2018).
with t as (
    select fips as area, month, total_nonfarm as jobs_k,
           lag(total_nonfarm, 1) over (partition by fips order by month) as prev_1,
           lag(total_nonfarm, 12) over (partition by fips order by month) as prev_12
    from {{ ref('fct_local_state_industry_monthly') }}
)
select 'state' as level, area, month, jobs_k, 100 * (jobs_k / prev_12 - 1) as pct_1y, 100 * (jobs_k / prev_1 - 1) as pct_1m
from t
where jobs_k >= 100 and not (month between date '2020-03-01' and date '2022-06-01')
  and not (area = '22' and month between date '2005-09-01' and date '2007-12-01')
  and (abs(jobs_k / prev_12 - 1) > 0.12 or abs(jobs_k / prev_1 - 1) > 0.04)
union all
select 'metro', cbsa, month, jobs_k, jobs_pct_1y, null from {{ ref('fct_local_metro_monthly') }}
where jobs_k >= 100 and not (month between date '2020-03-01' and date '2022-06-01')
  and not (cbsa in ('35380', '25060', '25220', '12940', '43340', '29700') and month between date '2005-09-01' and date '2007-12-01')
  and abs(jobs_pct_1y) > case when jobs_k >= 250 then 12 else 25 end
