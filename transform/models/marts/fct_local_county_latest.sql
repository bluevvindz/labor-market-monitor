-- One row per county: the newest month of LAUS estimates (not seasonally adjusted), the same month
-- a year earlier, and the county's own 2017-19 average for that calendar month ("normal"). The newest
-- month is preliminary. Counties with tiny labor forces swing a lot: the site sizes them by labor force.
with c as (
    select area_code as fips, month,
           max(case when measure = 'unemployment_rate' then value end) as unemployment_rate,
           max(case when measure = 'labor_force' then value end) as labor_force,
           max(case when measure = 'unemployed' then value end) as unemployed,
           max(case when measure = 'unemployment_rate' and preliminary = 'True' then 1 else 0 end) as preliminary
    from {{ ref('stg_laus_county') }}
    group by 1, 2
), latest as (
    select max(month) as month from c
), names as (
    select area_code as fips, max(area_name) as county from {{ ref('stg_laus_areas') }} where area_type = 'county' group by 1
), norm as (
    select c.fips, avg(c.unemployment_rate) as ur_2017_19
    from c, latest
    where c.month between date '2017-01-01' and date '2019-12-01' and extract(month from c.month) = extract(month from latest.month)
    group by 1 having count(c.unemployment_rate) = 3
)
select c.fips, substr(c.fips, 1, 2) as state_fips, n.county, c.month,
       c.unemployment_rate, c.labor_force, c.unemployed,
       y.unemployment_rate as ur_year_ago, nm.ur_2017_19 as ur_2017_19_same_month,
       c.preliminary = 1 as preliminary
from c
join latest on c.month = latest.month
left join names n on n.fips = c.fips
left join c y on y.fips = c.fips and y.month = {{ add_months('c.month', -12) }}
left join norm nm on nm.fips = c.fips
