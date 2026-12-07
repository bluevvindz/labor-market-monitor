-- Source values we hold back, from the reviewed list in seeds/held_values.csv. Each hold was
-- checked by a person against the source and names the exact value it holds: if the source
-- revises the value, the hold stops applying and the plausibility tests judge the new value.
-- Anything new and implausible is not held automatically; it blocks the publish until reviewed.
select h.dataset, h.fips, st.name as place, h.month, h.measure, b.value, h.reviewed, h.note as reason
from {{ ref('held_values') }} h
join {{ ref('stg_bls') }} b
  on b.industry_code = h.fips and b.month = h.month and b.measure = h.measure
 and b.program = 'jolts_state' and abs(b.value - h.value) < 0.001
left join {{ ref('states') }} st on st.fips = h.fips
where h.dataset = 'state_monthly'
