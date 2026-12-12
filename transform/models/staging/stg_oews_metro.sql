-- detailed occupations only; the all-occupations total row is in stg_oews_metro_totals
select * from {{ source('raw', 'oews_metro') }} where lower(o_group) = 'detailed'
