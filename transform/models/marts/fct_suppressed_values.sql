-- Every source value the site holds back, one row per series, place and period (audit 04, Dec 2026).
-- Two kinds of hold feed it:
--   * automatic: the anomaly check (lmm/anomaly.py) left the value out because it moved far more than
--     its series usually does; it awaits the next release, a revision or a person's review;
--   * reviewed: a person checked the value against the source and listed it in seeds/held_values.csv.
--     The seed names the exact value, so a revision makes it lapse and the new value is judged afresh.
-- A value can be both (Idaho, December 2025): it is listed once, with the person's review.
-- Values a person accepted (seeds/reviewed_anomalies.csv) are released, so they are not listed.
with auto as (
    select hold_id, source_table, series_key, place, fips, measure, measure_label, period as month, value,
           previous, ratio, first_flagged, publisher, reason,
           case when source_table = 'bls_series' and fips is not null then 'state_monthly' else source_table end as dataset
    from {{ ref('stg_anomaly_holds') }}
), seed as (
    -- a value reviewed twice is one hold: keep the latest review
    select dataset, fips, month, measure, value, max(reviewed) as reviewed, max(note) as note
    from {{ ref('held_values') }}
    group by 1, 2, 3, 4, 5
), auto_rows as (
    select a.dataset, a.fips, a.place, a.month, a.measure, a.measure_label, a.value, a.previous,
           s.reviewed, coalesce(s.note, a.reason) as reason,
           case when s.reviewed is not null then 'held after review' else 'held automatically, not yet reviewed' end as status,
           a.publisher, a.source_table, a.series_key, a.hold_id, a.first_flagged
    from auto a
    left join seed s
      on s.dataset = a.dataset and s.fips = a.fips and s.month = a.month and s.measure = a.measure
     and abs(s.value - a.value) < 0.001
), seed_rows as (
    -- reviewed holds the anomaly check isn't also holding: still active while the source keeps that value
    select h.dataset, h.fips, st.name as place, h.month, h.measure,
           case h.measure when 'layoffs_rate' then 'layoffs and discharges per 100 jobs' when 'hires_rate' then 'hires per 100 jobs'
                          when 'openings_rate' then 'job openings rate' else h.measure end as measure_label, b.value,
           cast(null as double precision) as previous, h.reviewed, h.note as reason, 'held after review' as status,
           'BLS' as publisher, 'bls_series' as source_table, cast(null as varchar) as series_key,
           cast(null as varchar) as hold_id, cast(null as timestamp with time zone) as first_flagged
    from seed h
    join {{ ref('stg_bls') }} b
      on b.industry_code = h.fips and b.month = h.month and b.measure = h.measure
     and b.program = 'jolts_state' and abs(b.value - h.value) < 0.001
    left join {{ ref('states') }} st on st.fips = h.fips
    where h.dataset = 'state_monthly'
      and not exists (select 1 from auto_rows a where a.dataset = h.dataset and a.fips = h.fips
                                                  and a.month = h.month and a.measure = h.measure)
)
select * from auto_rows
union all
select * from seed_rows
