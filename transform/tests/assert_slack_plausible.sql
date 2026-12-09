-- Slack measures within their historical ranges. Real hourly pay can jump during the pandemic because
-- low-paid workers lost jobs first (+7% a year in Apr 2020), so its +/-6% bound applies outside it.
select month, u6_rate, long_term_share, prime_lfpr, real_ahe_pct_1y, cpi_pct_1y from {{ ref('fct_labor_slack_monthly') }}
-- The long-term share collapsed in spring 2020 (4.0% in April) because nearly everyone unemployed was newly so.
where u6_rate not between 4 and 25 or prime_lfpr not between 78 and 87
   or (long_term_share not between 5 and 55 and month not between date '2020-03-01' and date '2021-06-01')
   or long_term_share not between 2 and 60
   or (abs(real_ahe_pct_1y) > 6 and month not between date '2020-03-01' and date '2021-06-01')
   or abs(real_ahe_pct_1y) > 12 or abs(cpi_pct_1y) > 15
