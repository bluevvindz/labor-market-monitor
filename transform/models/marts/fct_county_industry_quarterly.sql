-- Private jobs and pay by industry (supersector) for every county, plus each state and the U.S.,
-- quarterly (QCEW): all of 2019 as the pre-pandemic normal, then every quarter since 2023.
-- Suppressed cells (BLS hides a county's industry when it would reveal one employer) stay null and
-- `suppressed` is true: never read them as zero. Changes are computed from levels, not BLS's
-- over-the-year percentages, and a change is null when either end is suppressed.
-- share: the industry's share of the area's private jobs; us_share the same for the U.S.
-- lq: BLS's published location quotient, how concentrated the industry is locally against the U.S.
-- (1.0 = same as the country; 2.0 = twice as concentrated). BLS measures it against all jobs, public
-- included, so it differs a little from share / us_share.
-- DC: BLS publishes DC's industries for the state and suppresses the identical county, so the county
-- row takes the state's values.
with raw as (
    select area_fips, industry_code, agglvl_code, year, qtr, suppressed, month3_emplvl as emp,
           avg_wkly_wage as wage, lq_month3_emplvl as bls_lq
    from {{ ref('stg_qcew_industry') }}
    where area_fips not like '__999'           -- "unknown or undefined" county buckets
      and area_fips not in ('72000', '78000') -- Puerto Rico, Virgin Islands
      and substr(area_fips, 1, 2) not in ('72', '78')
),
base as (
    select r.*, case when agglvl_code in (11, 13) then 'us' when agglvl_code in (51, 53) then 'state' else 'county' end as area_type
    from raw r where area_fips <> '11001'
    union all
    select '11001', industry_code, agglvl_code + 20, year, qtr, suppressed, emp, wage, bls_lq, 'county'
    from raw where area_fips = '11000'
),
q as (
    select b.*, cast(cast(year as varchar) || '-' || lpad(cast(3 * qtr - 2 as varchar), 2, '0') || '-01' as date) as quarter_start
    from base b
),
tot as (select area_fips, year, qtr, emp as private_emp from q where industry_code = '10'),
us as (select year, qtr, industry_code, emp as us_emp from q where area_type = 'us'),
ustot as (select year, qtr, us_emp as us_private from us where industry_code = '10')
select q.area_type, q.area_fips as fips, t.area_title as name,
       substr(q.area_fips, 1, 2) as state_fips,
       q.industry_code,
       case q.industry_code
           when '10' then 'Total private' when '1011' then 'Natural resources and mining'
           when '1012' then 'Construction' when '1013' then 'Manufacturing'
           when '1021' then 'Trade, transportation, and utilities' when '1022' then 'Information'
           when '1023' then 'Financial activities' when '1024' then 'Professional and business services'
           when '1025' then 'Education and health services' when '1026' then 'Leisure and hospitality'
           when '1027' then 'Other services' end as industry,
       q.year, q.qtr, q.quarter_start, q.suppressed = 1 as suppressed,
       q.emp as employment, q.wage as avg_wkly_wage,
       case when tot.private_emp > 0 then q.emp / tot.private_emp end as share,
       case when ustot.us_private > 0 then us.us_emp / ustot.us_private end as us_share,
       q.bls_lq as lq,
       ya.emp as emp_1y_ago,
       case when ya.emp > 0 and q.emp is not null then 100 * (q.emp / ya.emp - 1) end as emp_pct_1y,
       b.emp as emp_2019,
       case when b.emp > 0 and q.emp is not null then 100 * (q.emp / b.emp - 1) end as emp_pct_vs_2019,
       case when ya.wage > 0 and q.wage is not null then 100 * (q.wage / ya.wage - 1) end as wage_pct_1y
from q
left join {{ ref('stg_qcew_titles') }} t on t.area_fips = q.area_fips
left join tot on tot.area_fips = q.area_fips and tot.year = q.year and tot.qtr = q.qtr
left join us on us.industry_code = q.industry_code and us.year = q.year and us.qtr = q.qtr
left join ustot on ustot.year = q.year and ustot.qtr = q.qtr
left join q ya on ya.area_fips = q.area_fips and ya.industry_code = q.industry_code and ya.year = q.year - 1 and ya.qtr = q.qtr
left join q b on b.area_fips = q.area_fips and b.industry_code = q.industry_code and b.year = 2019 and b.qtr = q.qtr
