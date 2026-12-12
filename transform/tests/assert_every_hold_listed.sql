-- Audit 04 (Dec 2026): the public list of held values showed none while 21 were held. Every value the
-- anomaly check holds must appear exactly once in fct_suppressed_values, and no series, place and
-- period may be listed twice (a value both held automatically and reviewed is one row).
with holds as (select hold_id from {{ ref('stg_anomaly_holds') }}),
listed as (select hold_id, count(*) as n from {{ ref('fct_suppressed_values') }} where hold_id is not null group by 1),
missing as (
    select h.hold_id, 'not listed' as problem from holds h left join listed l on l.hold_id = h.hold_id where l.hold_id is null
), dup_ids as (
    select hold_id, 'listed more than once' as problem from listed where n > 1
), dup_keys as (
    select min(coalesce(hold_id, fips)) as hold_id, 'same series, place and month twice' as problem
    from {{ ref('fct_suppressed_values') }}
    group by dataset, coalesce(series_key, fips), month, measure having count(*) > 1
)
select * from missing union all select * from dup_ids union all select * from dup_keys
