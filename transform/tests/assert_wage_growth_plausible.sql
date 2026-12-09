-- Atlanta Fed median wage growth (3-month averages) has run between about 1.5% and 7.5% since 1997.
-- Outside 0-12% for the overall series, or a switcher premium beyond +/-6 points, is a reading error
-- (a shifted column, a percent read as a fraction).
select series, month, value from {{ ref('fct_wage_growth_monthly') }}
where smoothing = '3mma'
  and ((series = 'Overall' and value not between 0 and 12) or (series = 'Switcher premium' and abs(value) > 6))
