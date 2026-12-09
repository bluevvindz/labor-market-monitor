-- Latest period available for each dataset, so every page can show how fresh it is and a
-- delayed federal release (shutdowns) shows up instead of hiding.
select 'bls' as source, program as dataset, max(month) as latest_period, count(distinct series_id) as series
from {{ ref('stg_bls') }} group by 1, 2
union all select 'indeed', 'postings_national', max(cast(date as date)), 1 from {{ ref('stg_indeed_postings') }}
union all select 'indeed', 'postings_sector', max(cast(date as date)), count(distinct sector) from {{ ref('stg_indeed_sector') }}
union all select 'indeed', 'postings_state', max(cast(date as date)), count(distinct state) from {{ ref('stg_indeed_state') }}
union all select 'indeed', 'postings_metro', max(cast(date as date)), count(distinct cbsa_code) from {{ ref('stg_indeed_metro') }}
union all select 'indeed', 'ai_tracker', max(cast(date as date)), 1 from {{ ref('stg_indeed_ai') }}
union all select 'dol', 'claims_national', max(week_ending), 1 from {{ ref('fct_claims_weekly') }}
union all select 'dol', 'claims_state', max(cast(week_ending as date)), count(distinct state) from {{ ref('stg_claims_state') }}
union all select 'qcew', 'areas', max(quarter_start), count(distinct area_fips) from {{ ref('fct_qcew_areas_quarterly') }}
union all select 'qcew', 'counties', max(quarter_start), count(distinct fips) from {{ ref('fct_qcew_county_quarterly') }}
union all select 'census', 'business_applications', max(month), count(distinct geo) from {{ ref('fct_business_applications_monthly') }}
union all select 'atlanta_fed', 'wage_tracker', max(month), count(distinct series) from {{ ref('fct_wage_growth_monthly') }}
