-- One row per detailed occupation (SOC 2018), national: employment and median wage from the newest
-- OEWS year and the year before, joined to the AI exposure score of Eloundou et al. (2023, "GPTs are
-- GPTs"). exposure_human_beta is the share of the occupation's tasks that people rated an LLM could
-- speed up by at least half (tasks needing extra software at half weight).
-- exposure_quintile is weighted by employment: quintile 5 is the most exposed fifth of all jobs, not
-- of occupations. An occupation that straddles a cut point goes wholly to the upper fifth, so the
-- fifths are close to, not exactly, 20% of jobs each.
with n as (select * from {{ ref('stg_oews_national') }}),
y as (select max(year) as latest from n),
cur as (select n.* from n, y where n.year = y.latest),
prev as (select n.* from n, y where n.year = y.latest - 1),
e as (select * from {{ ref('ai_exposure_occupation') }}),
-- OEWS publishes some occupations only as aggregates of SOC codes (31-1120 home health and personal
-- care aides = 31-1121 + 31-1122; 51-2090, 13-1020, 29-2010 ...). Those get the plain average of the
-- scored SOC codes they contain (same 5 leading digits), then of their minor group (4 digits).
-- exposure_method says which: exact, broad_group or minor_group. "All Other" codes are scored from the
-- few named O*NET specialties under them, so they are flagged too.
broad as (select substr(soc, 1, 6) as k, avg(exposure_human_beta) as h, avg(exposure_gpt4_beta) as g from e group by 1),
minor as (select substr(soc, 1, 5) as k, avg(exposure_human_beta) as h, avg(exposure_gpt4_beta) as g from e group by 1),
j as (
    select c.occ_code, c.occ_title, c.year, c.tot_emp as employment, p.tot_emp as employment_prev,
           c.a_median as median_annual_wage, c.h_median as median_hourly_wage,
           coalesce(e.exposure_human_beta, b.h, m.h) as exposure_human_beta,
           coalesce(e.exposure_gpt4_beta, b.g, m.g) as exposure_gpt4_beta,
           case when e.soc is not null and c.occ_title like '%All Other%' then 'all_other_proxy'
                when e.soc is not null then 'exact'
                when b.k is not null then 'broad_group'
                when m.k is not null then 'minor_group' end as exposure_method
    from cur c
    left join prev p on p.occ_code = c.occ_code
    left join e on e.soc = c.occ_code
    left join broad b on e.soc is null and b.k = substr(c.occ_code, 1, 6)
    left join minor m on e.soc is null and b.k is null and m.k = substr(c.occ_code, 1, 5)
),
ranked as (
    select j.*,
           sum(employment) over (order by exposure_human_beta, occ_code rows between unbounded preceding and current row)
             / sum(employment) over () as cum_share
    from j where exposure_human_beta is not null and employment is not null
)
select j.occ_code, j.occ_title, j.year, j.employment, j.employment_prev,
       case when j.employment_prev > 0 then 100.0 * (j.employment / j.employment_prev - 1) end as pct_1y,
       j.median_annual_wage, j.median_hourly_wage, j.exposure_human_beta, j.exposure_gpt4_beta, j.exposure_method,
       case when r.cum_share is null then null
            else least(5, cast(floor(r.cum_share * 5 - 0.000001) as integer) + 1) end as exposure_quintile
from j left join ranked r on r.occ_code = j.occ_code
