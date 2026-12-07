-- State layoffs rates above 10% a month would be a parsing or unit error, except in the March-May
-- 2020 lockdown, when BLS published real state rates up to about 17% (Nevada, March 2020: 17.3).
-- Regimes rule: the bound depends on the era, it is not widened for every month.
select fips, month, layoffs_rate from {{ ref('fct_state_monthly') }}
where (layoffs_rate > 10 and not (month between date '2020-03-01' and date '2020-05-01'))
   or layoffs_rate > 30
