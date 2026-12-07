-- BLS observations joined to the series catalog (transform/seeds/bls_series.csv).
select
    s.series_id, m.program, m.measure, m.industry_code, m.name, m.level, m.ai_group, m.freq, m.unit,
    cast(s.month as date) as month, s.value, s.footnotes
from {{ source('raw', 'bls_series') }} s
join {{ ref('bls_series') }} m on m.series_id = s.series_id
where s.value is not null
