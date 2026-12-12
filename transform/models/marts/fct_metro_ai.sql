-- One row per metro area, newest OEWS year: how exposed the metro's jobs are to AI (employment-weighted
-- mean score, and share of jobs in the nationally most exposed fifth of occupations).
-- Metro areas only (AREA_TYPE 4); nonmetropolitan areas are left out. Detailed-occupation counts cover
-- only the cells BLS publishes: suppressed cells (often small occupations) are missing, not zero.
-- Audit 19 (Dec 2026): the shares are among jobs with published detailed counts. employment_all is
-- BLS's all-occupations total, kept separate (never summed with its parts); coverage_pct says how much
-- of it the detailed counts reach. pct_top_fifth_low/high bound the share of ALL jobs: every
-- unallocated job outside the top fifth (low) or inside it (high). A sensitivity range, not an estimate.
with m as (select * from {{ ref('stg_oews_metro') }} where area_type = '4'),
t as (select area, year, employment_all from {{ ref('stg_oews_metro_totals') }} where area_type = '4'),
q as (select occ_code, exposure_human_beta, exposure_quintile from {{ ref('fct_occupation_ai') }}),
agg as (
    select m.area, m.area_title, max(m.year) as year,
           sum(m.tot_emp) as employment,
           sum(case when q.exposure_human_beta is not null then m.tot_emp end) as employment_scored,
           sum(m.tot_emp * q.exposure_human_beta) / nullif(sum(case when q.exposure_human_beta is not null then m.tot_emp end), 0)
             as exposure_mean,
           sum(case when q.exposure_quintile = 5 then m.tot_emp else 0 end) as employment_top_fifth,
           sum(case when q.exposure_quintile is not null then m.tot_emp end) as employment_quintiled
    from m left join q on q.occ_code = m.occ_code
    group by 1, 2
)
select a.area, a.area_title, a.year, a.employment, a.employment_scored, a.exposure_mean,
       100.0 * a.employment_top_fifth / nullif(a.employment_quintiled, 0) as pct_jobs_top_fifth,
       t.employment_all,
       case when t.employment_all > 0 then 100.0 * a.employment_quintiled / t.employment_all end as coverage_pct,
       case when t.employment_all > 0 then 100.0 * a.employment_top_fifth / t.employment_all end as pct_top_fifth_low,
       case when t.employment_all > 0
            then 100.0 * (a.employment_top_fifth + greatest(t.employment_all - a.employment_quintiled, 0)) / t.employment_all end
         as pct_top_fifth_high
from agg a
left join t on t.area = a.area and t.year = a.year
