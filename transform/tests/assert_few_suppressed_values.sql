-- Holding a value is for a one-off oddity at the source, reviewed by a person. More than 3 active
-- holds means something systematic (units, parsing, a series change) that should be fixed, not held.
select count(*) as held from {{ ref('fct_suppressed_values') }} having count(*) > 3
