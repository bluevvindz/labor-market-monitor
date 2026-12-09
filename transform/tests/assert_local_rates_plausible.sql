-- Era-aware ranges for local unemployment rates. Outside the pandemic (Mar 2020-Jun 2021) no state
-- has topped 16% since 2000 (Michigan peaked near 14.9% in 2009), and no metro 35% (El Centro, CA,
-- the highest, ran near 30% in the early 2010s); during the pandemic Nevada and Las Vegas passed 30%.
-- Counties with 5,000+ workers stay under 45% outside the pandemic and 60% in it.
select 'state' as level, fips as area, month, unemployment_rate from {{ ref('fct_local_state_monthly') }}
where unemployment_rate > case when month between date '2020-03-01' and date '2021-06-01' then 35 else 16 end
union all
select 'metro', cbsa, month, unemployment_rate from {{ ref('fct_local_metro_monthly') }}
where unemployment_rate > case when month between date '2020-03-01' and date '2021-06-01' then 45 else 35 end
union all
select 'county', area_code, month, value from {{ ref('stg_laus_county') }} c
where measure = 'unemployment_rate'
  and value > case when month between date '2020-03-01' and date '2021-06-01' then 60 else 45 end
  and exists (select 1 from {{ ref('stg_laus_county') }} l where l.area_code = c.area_code and l.month = c.month
              and l.measure = 'labor_force' and l.value >= 5000)
