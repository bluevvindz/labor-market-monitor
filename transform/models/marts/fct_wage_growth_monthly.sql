-- Federal Reserve Bank of Atlanta Wage Growth Tracker: median 12-month growth in hourly pay of the
-- same workers a year apart, percent. smoothing '3mma' = 3-month moving average (main sheet);
-- '12mma' = 12-month moving average (wage-quartile sheet). switcher_premium rows are ours:
-- job switchers minus job stayers, 3-month averages.
select series, smoothing, month, value from {{ ref('stg_wage_tracker') }}
union all
select 'Switcher premium', '3mma', s.month, s.value - t.value
from {{ ref('stg_wage_tracker') }} s
join {{ ref('stg_wage_tracker') }} t on t.month = s.month and t.series = 'Job Stayer' and t.smoothing = '3mma'
where s.series = 'Job Switcher' and s.smoothing = '3mma'
