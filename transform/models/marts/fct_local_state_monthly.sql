-- LAUS state estimates (seasonally adjusted), one row per state and month since 2000: unemployment
-- rate, labor force, employed, unemployed, participation and employment-population ratio, plus the
-- state's own 2017-19 average rate ("normal") and the rate a year earlier. The newest month is
-- preliminary and is revised the next month. October 2025 is missing: the household survey was not
-- collected during the federal shutdown, and BLS published no estimate for it.
with s as (
    select area_code as fips, month,
           max(case when measure = 'unemployment_rate' then value end) as unemployment_rate,
           max(case when measure = 'labor_force' then value end) as labor_force,
           max(case when measure = 'employed' then value end) as employed,
           max(case when measure = 'unemployed' then value end) as unemployed,
           max(case when measure = 'participation_rate' then value end) as participation_rate,
           max(case when measure = 'emp_pop_ratio' then value end) as emp_pop_ratio,
           max(case when measure = 'unemployment_rate' and preliminary = 'True' then 1 else 0 end) as preliminary
    from {{ ref('stg_laus_state') }}
    where seasonal = 'S'
    group by 1, 2
), base as (
    select fips, avg(unemployment_rate) as ur_2017_19, avg(participation_rate) as lfpr_2017_19
    from s where month between date '2017-01-01' and date '2019-12-01'
    group by 1 having count(unemployment_rate) = 36
)
select st.fips, st.abbr, st.name as state, s.month,
       s.unemployment_rate, s.labor_force, s.employed, s.unemployed, s.participation_rate, s.emp_pop_ratio,
       b.ur_2017_19, b.lfpr_2017_19,
       y.unemployment_rate as ur_year_ago,
       s.preliminary = 1 as preliminary
from s
join {{ ref('states') }} st on st.fips = s.fips
left join base b on b.fips = s.fips
left join s y on y.fips = s.fips and y.month = {{ add_months('s.month', -12) }}
