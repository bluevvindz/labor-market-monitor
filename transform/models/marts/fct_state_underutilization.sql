-- BLS alternative measures of labor underutilization (U-1 to U-6) for every state and DC, as
-- 4-quarter moving averages, plus the U.S. (all states summed, as BLS builds its "Total, all states"
-- row). Each row is a window filed under its last month (period_end). Windows that include October
-- 2025 average 11 months (no CPS was collected that month) and carry excludes_oct_2025.
-- *_2017_19: the average of the calendar-year windows 2017, 2018 and 2019, the state's pre-pandemic
-- normal (requires all three).
--   U-3 = unemployed / labor force (the official definition)
--   U-4 adds discouraged workers (want a job, stopped looking because they think none is available)
--   U-5 adds all marginally attached (want a job, looked in the past year, not in the past 4 weeks)
--   U-6 adds part-timers who want full-time work ("part time for economic reasons")
with s as (
    select fips, area, start_year, start_qtr, end_year, end_qtr, month as period_end, period_label, excludes_oct_2025,
           u1, u2, u3, u4, u5, u6
    from {{ ref('stg_stalt') }}
),
us as (
    select 'US' as fips, 'United States' as area, min(start_year) as start_year, min(start_qtr) as start_qtr,
           end_year, end_qtr, month as period_end,
           max(period_label) as period_label, max(excludes_oct_2025) as excludes_oct_2025,
           round(cast(100.0 * sum(unemployed_15w) / sum(labor_force) as numeric(20, 8)), 1) as u1,
           round(cast(100.0 * sum(job_losers) / sum(labor_force) as numeric(20, 8)), 1) as u2,
           round(cast(100.0 * sum(unemployed) / sum(labor_force) as numeric(20, 8)), 1) as u3,
           round(cast(100.0 * (sum(unemployed) + sum(discouraged)) / (sum(labor_force) + sum(discouraged)) as numeric(20, 8)), 1) as u4,
           round(cast(100.0 * (sum(unemployed) + sum(marginally_attached)) / (sum(labor_force) + sum(marginally_attached)) as numeric(20, 8)), 1) as u5,
           round(cast(100.0 * (sum(unemployed) + sum(marginally_attached) + sum(part_time_economic))
                      / (sum(labor_force) + sum(marginally_attached)) as numeric(20, 8)), 1) as u6
    from {{ ref('stg_stalt') }}
    group by end_year, end_qtr, month
    having count(*) = 51
),
a as (
    select fips, area, start_year, start_qtr, end_year, end_qtr, period_end, period_label, excludes_oct_2025,
           cast(u1 as double precision) as u1, cast(u2 as double precision) as u2, cast(u3 as double precision) as u3,
           cast(u4 as double precision) as u4, cast(u5 as double precision) as u5, cast(u6 as double precision) as u6
    from s
    union all
    select fips, area, start_year, start_qtr, end_year, end_qtr, period_end, period_label, excludes_oct_2025,
           cast(u1 as double precision), cast(u2 as double precision), cast(u3 as double precision),
           cast(u4 as double precision), cast(u5 as double precision), cast(u6 as double precision)
    from us
),
normal as (
    select fips, avg(u1) as u1_2017_19, avg(u2) as u2_2017_19, avg(u3) as u3_2017_19,
           avg(u4) as u4_2017_19, avg(u5) as u5_2017_19, avg(u6) as u6_2017_19
    from a where end_qtr = 4 and end_year between 2017 and 2019
    group by fips having count(*) = 3
)
select a.*, n.u1_2017_19, n.u2_2017_19, n.u3_2017_19, n.u4_2017_19, n.u5_2017_19, n.u6_2017_19,
       a.u6 - a.u3 as u6_minus_u3
from a left join normal n on n.fips = a.fips
