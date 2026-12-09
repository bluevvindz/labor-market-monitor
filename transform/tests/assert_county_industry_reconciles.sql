-- QCEW county-by-industry cells must add up where BLS says they do (raw table, before any filtering):
--  1. a state's industry equals the sum of its counties (including the "unknown county" bucket) within
--     0.1%, whenever none of those county cells is suppressed; when some are, the published counties
--     can't exceed the state;
--  2. a county's industries can't add up to more than its private total (the "unclassified"
--     industry is left out, so they can fall short);
--  3. a suppressed cell is null, never zero, and an unsuppressed cell has a value.
with r as (select * from {{ ref('stg_qcew_industry') }}),
cty as (
    select substr(area_fips, 1, 2) as st, industry_code, year, qtr,
           sum(month3_emplvl) as emp, max(suppressed) = 1 as any_hidden
    from r where agglvl_code = 73 group by 1, 2, 3, 4
),
st as (select substr(area_fips, 1, 2) as st, industry_code, year, qtr, month3_emplvl as emp
       from r where agglvl_code = 53 and suppressed = 0)
select 'state vs county sum' as check_name, st.st || '000' as area, st.industry_code, st.year, st.qtr,
       st.emp as published, cty.emp as ours
from st join cty using (st, industry_code, year, qtr)
where st.emp > 0
  and ((not cty.any_hidden and abs(coalesce(cty.emp, 0) / st.emp - 1) > 0.001)
       or (cty.any_hidden and coalesce(cty.emp, 0) > st.emp * 1.001))
union all
select 'industries above private total', i.area_fips, '10', i.year, i.qtr, t.month3_emplvl, sum(i.month3_emplvl)
from r i join r t on t.area_fips = i.area_fips and t.year = i.year and t.qtr = i.qtr and t.industry_code = '10'
where i.industry_code <> '10' and t.month3_emplvl > 0
group by i.area_fips, i.year, i.qtr, t.month3_emplvl
having sum(i.month3_emplvl) > t.month3_emplvl * 1.001
union all
select 'suppressed cell has a value', area_fips, industry_code, year, qtr, null, month3_emplvl
from r where suppressed = 1 and (month3_emplvl is not null or avg_wkly_wage is not null)
union all
select 'published cell is empty', area_fips, industry_code, year, qtr, null, null
from r where suppressed = 0 and month3_emplvl is null
