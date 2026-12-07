-- State layoffs rates above 10% a month would be a parsing or unit error.
select fips, month, layoffs_rate from {{ ref('fct_state_monthly') }} where layoffs_rate > 10
