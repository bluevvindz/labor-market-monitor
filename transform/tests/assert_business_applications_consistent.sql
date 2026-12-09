-- Subsets can't exceed the total, and the U.S. total must sit in a plausible range
-- (2004-2019: about 180,000-320,000 a month; the record since 2020 is under 600,000).
select geo, month, applications, high_propensity, with_planned_wages from {{ ref('fct_business_applications_monthly') }}
where high_propensity > applications * 1.001 or with_planned_wages > applications * 1.001
   or (geo = 'US' and applications not between 120000 and 900000)
