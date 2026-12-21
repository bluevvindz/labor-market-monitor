{#- Rows of a LAUS sub-state table, without trailing months that only a few areas have published yet.
    A month is complete when at least half as many areas report an unemployment rate as in the
    month with the most. Months up to the newest complete month are all kept. -#}
{% macro complete_months(relation) %}
with per_month as (
    select month, count(distinct area_code) as areas
    from {{ relation }} where measure = 'unemployment_rate' group by 1
), newest_complete as (
    select max(month) as month from per_month
    where areas >= 0.5 * (select max(areas) from per_month)
)
select r.* from {{ relation }} r
where r.month <= (select month from newest_complete)
{% endmacro %}
