-- The state reports must add up to DOL's national not-seasonally-adjusted totals (50 states, DC,
-- Puerto Rico and the Virgin Islands) wherever both exist, within 1.5%: the two files are revised on
-- slightly different days. This is what lets fct_claims_weekly fill the latest weeks from the state sum.
with st as (
    select week_ending, sum(initial_claims) as ic from {{ ref('stg_claims_state') }} group by 1
)
select n.week_ending, n.ic_nsa as national, st.ic as state_sum
from {{ ref('stg_claims_national') }} n join st on st.week_ending = n.week_ending
where n.week_ending >= date '2010-01-01' and n.ic_nsa > 0
  and abs(st.ic / n.ic_nsa - 1) > 0.015
