-- Payroll jobs by industry (BLS CES, seasonally adjusted), with changes over 1 month, 1 year,
-- 3 years and against February 2020, plus average hourly earnings where BLS publishes them.
with emp as (
    select industry_code, name, level, ai_group, month, value as employees_k
    from {{ ref('stg_bls') }} where program = 'ces' and measure = 'employees'
), ahe as (
    select industry_code, month, value as avg_hourly_earnings
    from {{ ref('stg_bls') }} where program = 'ces' and measure = 'avg_hourly_earnings'
), base as (
    select industry_code, employees_k as feb2020_k from emp where month = cast('2020-02-01' as date)
), j as (
    select e.*, a.avg_hourly_earnings,
           lag(e.employees_k, 1) over w as prev_1m,
           lag(e.employees_k, 12) over w as prev_12m,
           lag(e.employees_k, 36) over w as prev_36m,
           lag(a.avg_hourly_earnings, 12) over w as ahe_prev_12m,
           lag(e.month, 12) over w as month_12m_ago,
           lag(e.month, 36) over w as month_36m_ago
    from emp e left join ahe a on a.industry_code = e.industry_code and a.month = e.month
    window w as (partition by e.industry_code order by e.month)
)
select
    j.industry_code, j.name, j.level, j.ai_group, j.month, j.employees_k,
    j.employees_k - j.prev_1m as change_1m_k,
    -- a lag is only a year (or 3 years) back when no month is missing in between
    case when j.month_12m_ago = {{ add_months('j.month', -12) }} then 100 * ({{ safe_div('j.employees_k', 'j.prev_12m') }} - 1) end as pct_1y,
    case when j.month_36m_ago = {{ add_months('j.month', -36) }} then 100 * ({{ safe_div('j.employees_k', 'j.prev_36m') }} - 1) end as pct_3y,
    100 * ({{ safe_div('j.employees_k', 'b.feb2020_k') }} - 1) as pct_vs_feb2020,
    j.avg_hourly_earnings,
    case when j.month_12m_ago = {{ add_months('j.month', -12) }} then 100 * ({{ safe_div('j.avg_hourly_earnings', 'j.ahe_prev_12m') }} - 1) end as ahe_pct_1y
from j left join base b on b.industry_code = j.industry_code
