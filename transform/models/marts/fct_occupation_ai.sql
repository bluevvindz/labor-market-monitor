-- One row per detailed occupation (SOC 2018), national: employment and median wage from the newest
-- OEWS year and the year before, joined to the AI exposure score of Eloundou et al. (2023, "GPTs are
-- GPTs"). exposure_human_beta is the share of the occupation's tasks that people rated an LLM could
-- speed up by at least half (tasks needing extra software at half weight).
-- exposure_quintile is weighted by employment: quintile 5 is the most exposed fifth of all jobs, not
-- of occupations.
with n as (select * from {{ ref('stg_oews_national') }}),
y as (select max(year) as latest from n),
cur as (select n.* from n, y where n.year = y.latest),
prev as (select n.* from n, y where n.year = y.latest - 1),
j as (
    select c.occ_code, c.occ_title, c.year, c.tot_emp as employment, p.tot_emp as employment_prev,
           c.a_median as median_annual_wage, c.h_median as median_hourly_wage,
           e.exposure_human_beta, e.exposure_gpt4_beta
    from cur c
    left join prev p on p.occ_code = c.occ_code
    left join {{ ref('ai_exposure_occupation') }} e on e.soc = c.occ_code
),
ranked as (
    select j.*,
           sum(employment) over (order by exposure_human_beta, occ_code rows between unbounded preceding and current row)
             / sum(employment) over () as cum_share
    from j where exposure_human_beta is not null and employment is not null
)
select j.occ_code, j.occ_title, j.year, j.employment, j.employment_prev,
       case when j.employment_prev > 0 then 100.0 * (j.employment / j.employment_prev - 1) end as pct_1y,
       j.median_annual_wage, j.median_hourly_wage, j.exposure_human_beta, j.exposure_gpt4_beta,
       case when r.cum_share is null then null
            else least(5, cast(floor(r.cum_share * 5 - 0.000001) as integer) + 1) end as exposure_quintile
from j left join ranked r on r.occ_code = j.occ_code
