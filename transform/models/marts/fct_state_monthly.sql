-- One row per state and month: unemployment rate (LAUS), JOLTS openings/hires/layoffs rates
-- (state estimates), and the Indeed postings index (monthly mean of weekly readings).
with bls as (
    select industry_code as fips, month,
           max(case when measure = 'unemployment_rate' then value end) as unemployment_rate,
           max(case when measure = 'openings_rate' then value end) as openings_rate,
           max(case when measure = 'hires_rate' then value end) as hires_rate,
           max(case when measure = 'layoffs_rate' then value end) as layoffs_rate
    from {{ ref('stg_bls') }} b where program in ('laus_state', 'jolts_state')
      -- reviewed holds (seeds/held_values.csv via fct_suppressed_values) are left out, not published
      and not exists (select 1 from {{ ref('fct_suppressed_values') }} h
                      where h.dataset = 'state_monthly' and h.fips = b.industry_code
                        and h.month = b.month and h.measure = b.measure)
    group by 1, 2
), ind as (
    select state as abbr, {{ trunc_to('month', 'date') }} as month, avg(index_sa) as postings_index
    from {{ ref('stg_indeed_state') }} group by 1, 2
), keys as (
    select s.fips, s.abbr, s.name, m.month
    from {{ ref('states') }} s
    cross join (select month from bls union select month from ind) m
)
select k.fips, k.abbr, k.name as state, k.month,
       b.unemployment_rate, b.openings_rate, b.hires_rate, b.layoffs_rate, i.postings_index
from keys k
left join bls b on b.fips = k.fips and b.month = k.month
left join ind i on i.abbr = k.abbr and i.month = k.month
where coalesce(b.unemployment_rate, b.openings_rate, b.hires_rate, b.layoffs_rate, i.postings_index) is not null
