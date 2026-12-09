-- One row per metro area: its name and states (from the LAUS area title), the newest month of
-- unemployment (unadjusted, against a year earlier and the metro's 2017-19 normal for that month),
-- payroll jobs with their change over a year, and the latest Indeed postings index (Feb 1 2020 = 100;
-- monthly mean of the newest month with at least four weekly readings, so a partial month never
-- stands in for a whole one). Indeed covers the larger metros only.
with names as (
    select area_code as cbsa, max(area_name) as title from {{ ref('stg_laus_areas') }} where area_type = 'metro' group by 1
), latest_ur as (
    select cbsa, max(month) as month from {{ ref('fct_local_metro_monthly') }} where unemployment_rate is not null group by 1
), latest_jobs as (
    select cbsa, max(month) as month from {{ ref('fct_local_metro_monthly') }} where jobs_k is not null group by 1
), post as (
    select cbsa_code as cbsa, {{ trunc_to('month', 'week_ending') }} as month, avg(postings_index) as postings_index
    from {{ ref('fct_postings_metro_weekly') }} group by 1, 2 having count(*) >= 4
), post_latest as (
    select p.* from post p join (select cbsa, max(month) as month from post group by 1) m on m.cbsa = p.cbsa and m.month = p.month
)
select n.cbsa,
       trim(replace(n.title, 'Metropolitan Statistical Area', '')) as metro,
       trim(split_part(split_part(n.title, ', ', 2), ' ', 1)) as states,
       u.month as ur_month, mu.unemployment_rate, mu.ur_year_ago, mu.ur_2017_19_same_month, mu.labor_force,
       j.month as jobs_month, mj.jobs_k, mj.jobs_sa, mj.jobs_pct_1y,
       pl.month as postings_month, pl.postings_index,
       mu.preliminary
from names n
left join latest_ur u on u.cbsa = n.cbsa
left join {{ ref('fct_local_metro_monthly') }} mu on mu.cbsa = n.cbsa and mu.month = u.month
left join latest_jobs j on j.cbsa = n.cbsa
left join {{ ref('fct_local_metro_monthly') }} mj on mj.cbsa = n.cbsa and mj.month = j.month
left join post_latest pl on pl.cbsa = n.cbsa
