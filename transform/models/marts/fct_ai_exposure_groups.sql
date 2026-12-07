-- Jobs grouped by AI exposure fifth (employment-weighted, see fct_occupation_ai): total employment in
-- the newest OEWS year and the year before, for occupations present in both years.
select exposure_quintile, max(year) as year,
       count(*) as occupations,
       sum(employment) as employment,
       sum(case when employment_prev is not null then employment end) as employment_matched,
       sum(employment_prev) as employment_prev,
       100.0 * (sum(case when employment_prev is not null then employment end) / nullif(sum(employment_prev), 0) - 1) as pct_1y,
       sum(median_annual_wage * employment) / nullif(sum(case when median_annual_wage is not null then employment end), 0)
         as avg_median_wage,
       min(exposure_human_beta) as exposure_min, max(exposure_human_beta) as exposure_max
from {{ ref('fct_occupation_ai') }}
where exposure_quintile is not null
group by 1
