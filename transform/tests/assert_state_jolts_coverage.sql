-- Audit 27 (Dec 2026): state JOLTS now arrives once a year as a batch of monthly figures. A release
-- that leaves out a state, or a partial fetch, should be noticed: every state and DC should have hires
-- and layoffs for the latest month (a value we hold back counts as published). A warning, not a
-- publish blocker: the rest of the site must keep updating while a single state's series is chased.
{{ config(severity='warn') }}
with last as (
    select max(month) as month from {{ ref('fct_state_monthly') }} where layoffs_rate is not null
), held as (
    select fips, measure from {{ ref('fct_suppressed_values') }} h, last
    where h.dataset = 'state_monthly' and h.month = last.month
), covered as (
    select s.fips
    from {{ ref('fct_state_monthly') }} s, last
    where s.month = last.month
      and (s.layoffs_rate is not null or exists (select 1 from held h where h.fips = s.fips and h.measure = 'layoffs_rate'))
      and (s.hires_rate is not null or exists (select 1 from held h where h.fips = s.fips and h.measure = 'hires_rate'))
)
select (select month from last) as month, count(*) as areas_with_data
from covered
having count(*) < 51
