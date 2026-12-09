-- The state reports must add up to DOL's national not-seasonally-adjusted totals (50 states, DC,
-- Puerto Rico and the Virgin Islands) wherever both exist: this is what lets fct_claims_weekly fill the
-- latest weeks from the state sum. Within 1.5% for new claims and 2.5% for continued claims (the two
-- files are revised on slightly different days; continued claims run 1.6% apart in Aug 2026),
-- except Mar 2020-Dec 2021, when states estimated, reprocessed backlogs and paused reporting (California,
-- Sep-Oct 2020) and the files disagree by more: 10% then.
-- Checked for new claims by week and for continued claims by the week they reflect.
with st_ic as (
    select week_ending, sum(initial_claims) as v, count(initial_claims) as n from {{ ref('stg_claims_state') }} group by 1
), st_cc as (
    select reflect_week as week_ending, sum(continued_claims) as v, count(continued_claims) as n
    from {{ ref('stg_claims_state') }} where reflect_week is not null group by 1
), both_ as (
    select n.week_ending, 'initial' as measure, n.ic_nsa as national, s.v as state_sum, s.n as areas
    from {{ ref('stg_claims_national') }} n join st_ic s on s.week_ending = n.week_ending where n.ic_nsa > 0
    union all
    select n.week_ending, 'continued', n.cc_nsa, s.v, s.n
    from {{ ref('stg_claims_national') }} n join st_cc s on s.week_ending = n.week_ending where n.cc_nsa > 0
)
select * from both_
where week_ending >= date '2010-01-01' and areas >= 50
  and abs(state_sum / national - 1) > case when week_ending between date '2020-03-01' and date '2021-12-31' then 0.10
                                           when measure = 'continued' then 0.025 else 0.015 end
