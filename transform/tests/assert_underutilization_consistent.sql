-- State alternative measures (U-1 to U-6) must hang together:
--  1. each broader measure is at least the narrower one it adds to: U-1 and U-2 <= U-3 <= U-4 <= U-5
--     <= U-6 (0.1 allowed for rounding);
--  2. U-6 recomputed from BLS's own counts matches the published U-6 within 0.15 points (rounding of
--     counts to hundreds);
--  3. every window ends a quarter and spans exactly 4 quarters (a window missing a state is a warning,
--     assert_underutilization_coverage.sql, and the source itself refuses an incomplete newest window);
--  4. plausible levels: U-3 1-20% and U-6 2-35% (the 2020 windows reach ~15% and ~28% in Nevada);
--  5. real data only: the summed U.S. U-3 is within 0.3 points of the average national unemployment
--     rate (CPS, seasonally adjusted) over the same 12 months, a check that a state wasn't dropped or
--     a column shifted. Windows that skip October 2025 average the other 11 months on both sides.
with s as (select * from {{ ref('stg_stalt') }})
select 'measures out of order' as check_name, fips, month, u3 as value
from s where u1 > u3 + 0.1 or u2 > u3 + 0.1 or u3 > u4 + 0.1 or u4 > u5 + 0.1 or u5 > u6 + 0.1
union all
select 'U-6 does not match its counts', fips, month, u6
from s where labor_force > 0 and abs(100.0 * (unemployed + marginally_attached + part_time_economic)
                                     / (labor_force + marginally_attached) - u6) > 0.15
union all
select 'window not 4 quarters', fips, month, end_qtr
from s where (end_year * 4 + end_qtr) - (start_year * 4 + start_qtr) <> 3
union all
select 'rate out of range', fips, month, u6
from s where u3 < 1 or u3 > 20 or u6 < 2 or u6 > 35
{% if env_var('LMM_GOLDEN', '1') == '1' %}
union all
select 'U.S. sum vs national rate', u.fips, u.period_end, u.u3
from {{ ref('fct_state_underutilization') }} u
join (
    select s.month, avg(n.unemployment_rate) as ur
    from (select distinct month from s) s
    join {{ ref('fct_national_monthly') }} n
      on n.month > {{ add_months('s.month', -12) }} and n.month <= s.month
     and n.month <> date '2025-10-01'
    group by s.month
    having count(*) >= 11
) n on n.month = u.period_end
where u.fips = 'US' and abs(u.u3 - n.ur) > 0.3
{% endif %}
