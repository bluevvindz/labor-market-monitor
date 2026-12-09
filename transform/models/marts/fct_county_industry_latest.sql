-- The newest quarter of fct_county_industry_quarterly: one row per area and industry.
select * from {{ ref('fct_county_industry_quarterly') }}
where quarter_start = (select max(quarter_start) from {{ ref('fct_county_industry_quarterly') }} where area_type = 'us')
