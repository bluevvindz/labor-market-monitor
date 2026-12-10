-- Golden figures: numbers a person copied by hand from the publishers' news releases (BLS, DOL,
-- Census) or a second channel (FRED for the Atlanta Fed tracker) (a different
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
    union all
    select 'cps', 'national', 'u6_rate', month, u6_rate from {{ ref('fct_labor_slack_monthly') }}
    union all
    select 'cps', 'national', 'long_term_share', month, long_term_share from {{ ref('fct_labor_slack_monthly') }}
    union all
    select 'claims', 'US', 'ic_nsa', week_ending, ic_nsa from {{ ref('fct_claims_weekly') }}
    union all
    select 'claims', 'US', 'cc_nsa', week_ending, cc_nsa from {{ ref('fct_claims_weekly') }}
    union all
    select 'claims', 'US', 'ic_sa', week_ending, ic_sa from {{ ref('fct_claims_weekly') }}
    union all
    select 'claims', 'US', 'cc_sa', week_ending, cc_sa from {{ ref('fct_claims_weekly') }}
    union all
    select 'claims', 'US', 'ic_sa_4wk', week_ending, ic_sa_4wk from {{ ref('fct_claims_weekly') }}
    union all
    select 'qcew', area_fips, 'employment', quarter_start, employment from {{ ref('fct_qcew_areas_quarterly') }} where ownership = 'total'
    union all
    select 'qcew', area_fips, 'emp_pct_1y', quarter_start, emp_pct_1y from {{ ref('fct_qcew_areas_quarterly') }} where ownership = 'total'
    union all
    select 'qcew', area_fips, 'avg_wkly_wage', quarter_start, avg_wkly_wage from {{ ref('fct_qcew_areas_quarterly') }} where ownership = 'total'
    union all
    select 'qcew', area_fips, 'wage_pct_1y', quarter_start, wage_pct_1y from {{ ref('fct_qcew_areas_quarterly') }} where ownership = 'total'
    union all
    select 'qcew', fips, 'employment', quarter_start, employment from {{ ref('fct_qcew_county_quarterly') }}
    union all
    select 'qcew', fips, 'avg_wkly_wage', quarter_start, avg_wkly_wage from {{ ref('fct_qcew_county_quarterly') }}
    union all
    select 'qcew', fips, 'emp_pct_1y', quarter_start, emp_pct_1y from {{ ref('fct_qcew_county_quarterly') }}
    union all
    select 'qcew', fips, 'wage_pct_1y', quarter_start, wage_pct_1y from {{ ref('fct_qcew_county_quarterly') }}
    union all
    select 'bfs', geo, 'applications', month, applications from {{ ref('fct_business_applications_monthly') }}
    union all
    select 'oews', occ_code, 'employment', cast(cast(year as varchar) || '-05-01' as date), employment from {{ ref('fct_occupation_ai') }}
    union all
    select 'oews', occ_code, 'employment', cast(cast(year - 1 as varchar) || '-05-01' as date), employment_prev from {{ ref('fct_occupation_ai') }}
    union all
    select 'wgt', 'Overall', '3mma', month, value from {{ ref('fct_wage_growth_monthly') }} where series = 'Overall' and smoothing = '3mma'
    union all
    select 'laus_state', fips, 'unemployment_rate', month, unemployment_rate from {{ ref('fct_local_state_monthly') }}
    union all
    select 'laus_state', fips, 'labor_force', month, labor_force from {{ ref('fct_local_state_monthly') }}
    union all
    select 'laus_metro', cbsa, 'unemployment_rate', month, unemployment_rate from {{ ref('fct_local_metro_monthly') }}
    union all
    select 'laus_metro', cbsa, 'labor_force', month, labor_force from {{ ref('fct_local_metro_monthly') }}
    union all
    select 'sae_state', fips, 'jobs_k', month, total_nonfarm from {{ ref('fct_local_state_industry_monthly') }}
    union all
    select 'sae_metro', cbsa, 'jobs_nsa_k', month, jobs_nsa_k from {{ ref('fct_local_metro_monthly') }}
    union all
    select 'qcew_ind', fips || ':' || industry_code, 'employment', quarter_start, employment from {{ ref('fct_county_industry_quarterly') }}
    union all
    select 'qcew_ind', fips || ':' || industry_code, 'avg_wkly_wage', quarter_start, avg_wkly_wage from {{ ref('fct_county_industry_quarterly') }}
    union all
    select 'stalt', fips, 'u6', period_end, u6 from {{ ref('fct_state_underutilization') }}
    union all
    select 'stalt', fips, 'u3', period_end, u3 from {{ ref('fct_state_underutilization') }}
)
-- held values: the anomaly check left these out on purpose (named in the alert and on the Data page), so
-- a missing golden value there is a hold, not a failure. Matched by source and period.
, holds as (
    select distinct kind, period from {{ ref('stg_anomaly_holds') }}
)
select g.kind, g.code, g.measure, g.month, g.value as golden, o.value as ours, g.source
from {{ ref('golden_figures') }} g
left join ours o on o.kind = g.kind and o.code = g.code and o.measure = g.measure and o.month = g.month
where (o.value is null
       and not exists (select 1 from holds h where h.kind = g.kind and h.period = g.month)
       -- OEWS keeps only its two newest years; an older golden year has rolled out of the data, not
       -- failed. An empty OEWS table is not a roll-off: then every OEWS golden fails.
       and not (g.kind = 'oews' and g.month < coalesce((select cast(cast(max(year) - 1 as varchar) || '-05-01' as date) from {{ ref('fct_occupation_ai') }}), date '1900-01-01')))
   -- levels are checked as a share of the value, rates and percent changes in points
   or (g.measure in ('employees_k', 'ic_sa', 'cc_sa', 'ic_nsa', 'cc_nsa', 'ic_sa_4wk', 'employment', 'avg_wkly_wage', 'applications', 'labor_force', 'jobs_k', 'jobs_nsa_k')
       and abs(o.value / g.value - 1) > g.tolerance)
   or (g.measure not in ('employees_k', 'ic_sa', 'cc_sa', 'ic_nsa', 'cc_nsa', 'ic_sa_4wk', 'employment', 'avg_wkly_wage', 'applications', 'labor_force', 'jobs_k', 'jobs_nsa_k')
       and abs(o.value - g.value) > g.tolerance)
