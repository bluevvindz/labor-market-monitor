-- Holding a value by review is for a one-off oddity at the source. More than 3 reviewed holds means
-- something systematic (units, parsing, a series change) that should be fixed, not held. Automatic
-- holds (lmm/anomaly.py) are listed too but are counted by the pipeline alert, not here.
select count(*) as held from {{ ref('fct_suppressed_values') }}
where status = 'held after review'
having count(*) > 3
