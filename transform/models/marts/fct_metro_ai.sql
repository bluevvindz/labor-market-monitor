-- One row per metro area, newest OEWS year: total employment in detailed occupations and how
-- exposed the metro's jobs are to AI (employment-weighted mean score, and share of jobs in the
-- nationally most exposed fifth of occupations).
-- Metro areas only (AREA_TYPE 4); nonmetropolitan areas are left out. Employment counts only the
-- cells BLS publishes: suppressed cells (often small occupations) are missing, not zero.
with m as (select * from {{ ref('stg_oews_metro') }} where area_type = '4'),
q as (select occ_code, exposure_human_beta, exposure_quintile from {{ ref('fct_occupation_ai') }})
select m.area, m.area_title, max(m.year) as year,
       sum(m.tot_emp) as employment,
       sum(case when q.exposure_human_beta is not null then m.tot_emp end) as employment_scored,
       sum(m.tot_emp * q.exposure_human_beta) / nullif(sum(case when q.exposure_human_beta is not null then m.tot_emp end), 0)
         as exposure_mean,
       100.0 * sum(case when q.exposure_quintile = 5 then m.tot_emp else 0 end)
         / nullif(sum(case when q.exposure_quintile is not null then m.tot_emp end), 0) as pct_jobs_top_fifth
from m left join q on q.occ_code = m.occ_code
group by 1, 2
