-- QCEW jobs and pay for every county (all ownerships), quarterly since 2019.
-- Small counties swing a lot from a single employer opening or closing; the site sizes them by jobs.
-- Suppressed cells (disclosure_code 'N', published as zeros) are nulls here.
select a.area_fips as fips, t.area_title as county, a.year, a.qtr,
       cast(cast(a.year as varchar) || '-' || lpad(cast(3 * a.qtr - 2 as varchar), 2, '0') || '-01' as date) as quarter_start,
       case when coalesce(a.disclosure_code, '') = 'N' then null else a.month3_emplvl end as employment,
       case when coalesce(a.disclosure_code, '') = 'N' then null else a.avg_wkly_wage end as avg_wkly_wage,
       case when coalesce(a.disclosure_code, '') = 'N' then null else a.oty_month3_emplvl_pct_chg end as emp_pct_1y,
       case when coalesce(a.disclosure_code, '') = 'N' then null else a.oty_avg_wkly_wage_pct_chg end as wage_pct_1y,
       a.disclosure_code
from {{ ref('stg_qcew_areas') }} a
left join {{ ref('stg_qcew_titles') }} t on t.area_fips = a.area_fips
where a.agglvl_code = 70 and a.own_code = 0 and a.year >= 2019
  and a.area_fips not like '__999'   -- "unknown or undefined" county buckets
