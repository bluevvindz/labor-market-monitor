-- Jobs grouped by AI exposure fifth (employment-weighted, see fct_occupation_ai) in the newest OEWS
-- year. No year-over-year change here: OEWS pools three years of survey panels, so neighbouring years
-- share most of their sample and BLS advises against using it as a time series.
select exposure_quintile, max(year) as year,
       count(*) as occupations,
       sum(employment) as employment,
       sum(median_annual_wage * employment) / nullif(sum(case when median_annual_wage is not null then employment end), 0)
         as avg_median_wage,
       100.0 * sum(case when median_annual_wage is null then employment else 0 end) / sum(employment)
         as pct_jobs_no_wage,
       min(exposure_human_beta) as exposure_min, max(exposure_human_beta) as exposure_max
from {{ ref('fct_occupation_ai') }}
where exposure_quintile is not null
group by 1
