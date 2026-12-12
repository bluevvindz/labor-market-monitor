-- Values the anomaly check (lmm/anomaly.py) is holding for review, left out of every other table.
select hold_id, source_table, kind, column_name, cast(period as date) as period, value,
       series_key, place, fips, measure, measure_label, previous, ratio, first_flagged, publisher, reason
from {{ source('raw', 'anomaly_holds') }}
