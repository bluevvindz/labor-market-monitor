-- Census Business Formation Statistics: applications to start a business, seasonally adjusted,
-- monthly, for the U.S. and each state. An application is intent, not a business; most never hire.
--   applications: all;  high_propensity: Census's model of likely employers;
--   with_planned_wages: the applicant gave a date to start paying wages;  corporations: corporate applicants
with p as (
    select geo, month,
           max(case when series = 'BA_BA' then value end) as applications,
           max(case when series = 'BA_HBA' then value end) as high_propensity,
           max(case when series = 'BA_WBA' then value end) as with_planned_wages,
           max(case when series = 'BA_CBA' then value end) as corporations
    from {{ ref('stg_bfs') }} group by 1, 2
)
select p.geo, case when p.geo = 'US' then 'United States' else st.name end as place, st.fips, p.month,
       p.applications, p.high_propensity, p.with_planned_wages, p.corporations,
       100 * {{ safe_div('p.with_planned_wages', 'p.applications') }} as pct_with_planned_wages
from p left join {{ ref('states') }} st on st.abbr = p.geo
