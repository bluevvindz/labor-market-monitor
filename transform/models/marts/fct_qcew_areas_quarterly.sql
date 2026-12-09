-- QCEW jobs and pay for the U.S., states and metro areas (MSAs), quarterly since 2017.
-- Ownership: total (all), private, federal (federal and private only for the U.S. and states).
-- employment is the third month of the quarter. emp_pct_1y and wage_pct_1y are BLS's own over-the-year
-- changes. emp_pct_vs_2019 compares with the same quarter of 2019 (pre-pandemic).
with q as (
    select a.*, t.area_title,
           case when a.agglvl_code in (10, 11) then 'us' when a.agglvl_code in (50, 51) then 'state' else 'msa' end as area_type,
           case a.own_code when 0 then 'total' when 5 then 'private' when 1 then 'federal' end as ownership,
           cast(cast(a.year as varchar) || '-' || lpad(cast(3 * a.qtr - 2 as varchar), 2, '0') || '-01' as date) as quarter_start
    from {{ ref('stg_qcew_areas') }} a
    left join {{ ref('stg_qcew_titles') }} t on t.area_fips = a.area_fips
    where a.agglvl_code in (10, 11, 50, 51, 40, 41) and a.year >= 2017
      and (a.agglvl_code not in (40, 41) or a.own_code = 0)
)
select q.area_fips, q.area_title, q.area_type, q.ownership, q.year, q.qtr, q.quarter_start,
       q.qtrly_estabs as establishments, q.month3_emplvl as employment, q.avg_wkly_wage,
       q.oty_month3_emplvl_pct_chg as emp_pct_1y, q.oty_avg_wkly_wage_pct_chg as wage_pct_1y,
       100 * ({{ safe_div('q.month3_emplvl', 'b.month3_emplvl') }} - 1) as emp_pct_vs_2019,
       q.disclosure_code
from q
left join {{ ref('stg_qcew_areas') }} b
  on b.area_fips = q.area_fips and b.own_code = q.own_code and b.year = 2019 and b.qtr = q.qtr
 and b.agglvl_code = q.agglvl_code
where q.ownership is not null
