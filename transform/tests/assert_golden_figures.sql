-- Golden figures: numbers a person copied by hand from the BLS news release tables (a different
-- channel from the API we ingest), with the table URL and date checked. Each must be reproduced
-- within its tolerance: 0.5% for payroll levels (tight enough to catch a seasonally adjusted vs
-- unadjusted mix-up, loose enough for monthly revisions; a large February benchmark may need a
-- re-check), 0.15
-- points for rates. Never edit a golden figure to make this pass. When a real revision moves a
-- value past its tolerance, re-check it against the current release and update value, source and
-- checked date together. Offline (fixture) runs skip this test.
{{ config(enabled=env_var('LMM_GOLDEN', '1') == '1') }}
with ours as (
    select 'ces' as kind, industry_code as code, 'employees_k' as measure, month, employees_k as value
    from {{ ref('fct_industry_jobs_monthly') }}
    union all
    select 'jolts', industry_code, measure, month, rate from {{ ref('fct_jolts_monthly') }}
    union all
    select 'cps', 'national', 'unemployment_rate', month, unemployment_rate from {{ ref('fct_national_monthly') }}
)
select g.kind, g.code, g.measure, g.month, g.value as golden, o.value as ours, g.source
from {{ ref('golden_figures') }} g
left join ours o on o.kind = g.kind and o.code = g.code and o.measure = g.measure and o.month = g.month
where o.value is null
   or (g.kind = 'ces' and abs(o.value / g.value - 1) > g.tolerance)
   or (g.kind <> 'ces' and abs(o.value - g.value) > g.tolerance)
