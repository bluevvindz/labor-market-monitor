-- Nonfarm business output, hours worked and productivity (BLS indexes, 2017 = 100), quarterly,
-- with year-over-year growth and the era each quarter falls in. The "growth vs jobs" view.
with p as (
    select month as quarter_start,
        max(case when measure = 'output_index' then value end) as output_index,
        max(case when measure = 'hours_index' then value end) as hours_index,
        max(case when measure = 'productivity_index' then value end) as productivity_index
    from {{ ref('stg_bls') }} where program = 'productivity'
    group by 1
), g as (
    select p.*,
        lag(output_index, 4) over w as output_4q, lag(hours_index, 4) over w as hours_4q,
        lag(productivity_index, 4) over w as prod_4q, lag(quarter_start, 4) over w as q_4q
    from p window w as (order by quarter_start)
)
select quarter_start, output_index, hours_index, productivity_index,
    case when q_4q = {{ add_months('quarter_start', -12) }} then 100 * ({{ safe_div('output_index', 'output_4q') }} - 1) end as output_yoy_pct,
    case when q_4q = {{ add_months('quarter_start', -12) }} then 100 * ({{ safe_div('hours_index', 'hours_4q') }} - 1) end as hours_yoy_pct,
    case when q_4q = {{ add_months('quarter_start', -12) }} then 100 * ({{ safe_div('productivity_index', 'prod_4q') }} - 1) end as productivity_yoy_pct,
    (select min(e.era_id) from {{ ref('eras') }} e
      where e.kind = 'regime' and quarter_start >= e.start_month
        and (e.end_month is null or quarter_start <= e.end_month)) as era_id,
    (select min(e.era_id) from {{ ref('eras') }} e
      where e.kind = 'recession' and quarter_start >= {{ trunc_to('quarter', 'e.start_month') }}
        and quarter_start <= e.end_month) as recession_id
from g
