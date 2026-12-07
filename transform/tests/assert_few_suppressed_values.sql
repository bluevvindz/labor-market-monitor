-- Holding a value is for a one-off oddity at the source. More than 3 held values means something
-- systematic (units, parsing, a series change), which must block the publish, not be hidden.
select count(*) as held from {{ ref('fct_suppressed_values') }} having count(*) > 3
