-- Average unemployment rate for every county in each era (transform/seeds/eras.csv) and over the
-- last 12 months, from monthly LAUS estimates. County rates are NOT seasonally adjusted, so a plain
-- average over an era that isn't whole years would carry a seasonal bias. Each era's average is
-- therefore "balanced": the mean of the twelve calendar-month means within the era. Eras shorter than
-- 12 months (the 2001 and 2020 recessions) are left out, and an era is published only when the county
-- has every month of it. The open-ended latest era is replaced by the last 12 months; a shutdown gap
-- (no October 2025 estimate) inside the window means no value, never a filled one.
with c as (
    select area_code as fips, month, value as unemployment_rate
    from {{ ref('stg_laus_county') }} where measure = 'unemployment_rate'
), latest as (
    select max(month) as month from c
), eras as (
    select era_id, label, start_month, end_month
    from {{ ref('eras') }} where start_month >= date '2000-01-01' and end_month is not null
    union all
    select 'last_12m', 'Last 12 months', {{ add_months('(select month from latest)', -11) }}, (select month from latest)
), eras_n as (
    select e.*, 12 * (extract(year from end_month) - extract(year from start_month))
                + (extract(month from end_month) - extract(month from start_month)) + 1 as n_months
    from eras e
), by_cal as (
    select c.fips, e.era_id, extract(month from c.month) as cal_month, avg(c.unemployment_rate) as ur, count(*) as n
    from c join eras_n e on c.month between e.start_month and e.end_month
    where e.n_months >= 12
    group by 1, 2, 3
)
select b.fips, e.era_id, e.label, e.start_month, e.end_month, avg(b.ur) as unemployment_rate, sum(b.n) as months
from by_cal b join eras_n e on e.era_id = b.era_id
group by 1, 2, 3, 4, 5, e.n_months
having sum(b.n) = e.n_months and count(*) = 12
