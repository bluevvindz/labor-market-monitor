-- Values the anomaly check (lmm/anomaly.py) is holding for review, left out of every other table.
select hold_id, source_table, kind, column_name, cast(period as date) as period, value
from {{ source('raw', 'anomaly_holds') }}
