-- detailed occupations only (the source also keeps the all-occupations total row)
select * from {{ source('raw', 'oews_national') }} where lower(o_group) = 'detailed'
