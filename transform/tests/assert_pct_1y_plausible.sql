-- A 12-month change beyond +/-60% would be a parsing or unit error, except across the pandemic
-- collapse and rebound (Mar 2020 to Jun 2021), when BLS recorded real swings of -50% and +57% for
-- whole industries (arts and recreation, food service) and larger ones for detailed industries.
select industry_code, month, pct_1y from {{ ref('fct_industry_jobs_monthly') }}
where (abs(pct_1y) > 60 and not (month between date '2020-03-01' and date '2021-06-01'))
   or abs(pct_1y) > 150
