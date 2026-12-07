-- JOLTS rates by industry (national), with each industry's own 2017-19 average as its "normal".
with r as (
    select industry_code, name, level, measure, month, value as rate
    from {{ ref('stg_bls') }} where program = 'jolts' and unit = 'percent'
), base as (
    select industry_code, measure, avg(rate) as rate_2017_19, count(*) as base_months
    from r where month between cast('2017-01-01' as date) and cast('2019-12-01' as date)
    group by 1, 2
)
select r.industry_code, r.name, r.level, r.measure, r.month, r.rate,
       b.rate_2017_19, r.rate - b.rate_2017_19 as diff_vs_2017_19, b.base_months
from r left join base b on b.industry_code = r.industry_code and b.measure = r.measure
