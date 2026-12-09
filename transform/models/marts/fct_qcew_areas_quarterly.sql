-- QCEW jobs and pay for the U.S., states and metro areas (MSAs), quarterly since 2017.
-- Ownership: total (all), private, federal (federal and private only for the U.S. and states).
-- employment is the third month of the quarter. emp_pct_1y and wage_pct_1y are BLS's own over-the-year
-- changes. emp_pct_vs_2019 compares with the same quarter of 2019 (pre-pandemic), for the U.S. and
-- states only: metro boundaries were redrawn (OMB 2023 delineations) during the period, so a metro's
-- 2019 rows can describe a different area. Cells BLS suppresses for confidentiality (disclosure_code
-- 'N') are published as zeros; they are nulls here.
with q as (
    select a.*, t.area_title,
           case when a.agglvl_code in (10, 11) then 'us' when a.agglvl_code in (50, 51) then 'state' else 'msa' end as area_type,
           case a.own_code when 0 then 'total' when 5 then 'private' when 1 then 'federal' end as ownership,
           coalesce(a.disclosure_code, '') = 'N' as suppressed,
           cast(cast(a.year as varchar) || '-' || lpad(cast(3 * a.qtr - 2 as varchar), 2, '0') || '-01' as date) as quarter_start
    from {{ ref('stg_qcew_areas') }} a
    left join {{ ref('stg_qcew_titles') }} t on t.area_fips = a.area_fips
    where a.agglvl_code in (10, 11, 50, 51, 40, 41) and a.year >= 2017
      and (a.agglvl_code not in (40, 41) or a.own_code = 0)
)
select q.area_fips, q.area_title, q.area_type, q.ownership, q.year, q.qtr, q.quarter_start,
       case when q.suppressed then null else q.qtrly_estabs end as establishments,
       case when q.suppressed then null else q.month3_emplvl end as employment,
       case when q.suppressed then null else q.avg_wkly_wage end as avg_wkly_wage,
       -- QCEW moved metros to OMB's 2023 boundaries with its 2024 data, and BLS's 2024 over-the-year
       -- changes for a redrawn metro compare the new area with the old one (Atlantic City +28.6% and
       -- Bend +18.2% in 2024 Q1, with pay falling). Metro changes for 2024 are left out.
       case when q.suppressed or (q.area_type = 'msa' and q.year = 2024) then null else q.oty_month3_emplvl_pct_chg end as emp_pct_1y,
       case when q.suppressed or (q.area_type = 'msa' and q.year = 2024) then null else q.oty_avg_wkly_wage_pct_chg end as wage_pct_1y,
       case when q.area_type <> 'msa' and not q.suppressed and coalesce(b.disclosure_code, '') <> 'N'
            then 100 * ({{ safe_div('q.month3_emplvl', 'b.month3_emplvl') }} - 1) end as emp_pct_vs_2019,
       q.disclosure_code
from q
left join {{ ref('stg_qcew_areas') }} b
  on b.area_fips = q.area_fips and b.own_code = q.own_code and b.year = 2019 and b.qtr = q.qtr
 and b.agglvl_code = q.agglvl_code
where q.ownership is not null
