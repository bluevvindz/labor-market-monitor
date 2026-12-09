-- National weekly unemployment insurance claims (DOL), seasonally adjusted, since 1967.
-- DOL's national file can trail the weekly news release by a few weeks; the state reports (ETA 539)
-- are current. For weeks the national file doesn't have yet, claims are the sum of the state reports
-- divided by DOL's own published seasonal factor for that week, rounded to the thousand as DOL rounds
-- (basis = 'state_sum'). assert_claims_states_reconcile checks the two agree where both exist.
with nat as (
    select * from {{ ref('stg_claims_national') }}
), st_ic as (
    select week_ending, sum(initial_claims) as ic_nsa, count(*) as n_states
    from {{ ref('stg_claims_state') }} group by 1
), st_cc as (
    select reflect_week as week_ending, sum(continued_claims) as cc_nsa
    from {{ ref('stg_claims_state') }} where reflect_week is not null group by 1
), weeks as (
    select week_ending from nat where ic_nsa is not null
    union select week_ending from st_ic where week_ending > (select max(week_ending) from nat where ic_nsa is not null)
                                      and n_states >= 50
), j as (
    select w.week_ending,
           case when n.ic_nsa is not null then 'dol_national' else 'state_sum' end as basis,
           coalesce(n.ic_nsa, s.ic_nsa) as ic_nsa,
           -- a week in DOL's national file keeps DOL's value (null if the anomaly check holds it); only weeks
           -- missing from that file are filled from the state sum
           case when n.ic_nsa is not null then n.ic_sa else round(s.ic_nsa / nullif(n.ic_sf, 0) * 100 / 1000) * 1000 end as ic_sa,
           coalesce(n.cc_nsa, c.cc_nsa) as cc_nsa,
           case when n.cc_nsa is not null then n.cc_sa else round(c.cc_nsa / nullif(n.cc_sf, 0) * 100 / 1000) * 1000 end as cc_sa,
           n.iur_sa,
           (select n2.covered_emp from nat n2 where n2.covered_emp is not null and n2.week_ending <= w.week_ending
            order by n2.week_ending desc limit 1) as covered_emp
    from weeks w
    left join nat n on n.week_ending = w.week_ending
    left join st_ic s on s.week_ending = w.week_ending
    left join st_cc c on c.week_ending = w.week_ending
)
select week_ending, basis, ic_nsa, ic_sa, cc_nsa, cc_sa, iur_sa, covered_emp,
       avg(ic_sa) over (order by week_ending rows between 3 preceding and current row) as ic_sa_4wk,
       avg(cc_sa) over (order by week_ending rows between 3 preceding and current row) as cc_sa_4wk,
       -- new claims per 100,000 covered jobs (4-week average): comparable across decades as the workforce grows
       100000 * avg(ic_sa) over (order by week_ending rows between 3 preceding and current row) / nullif(covered_emp, 0) as ic_per_100k,
       -- continued claims per new claim (4-week averages): how long people stay on benefits, a rough
       -- read on how hard it is to get hired again
       {{ safe_div('avg(cc_sa) over (order by week_ending rows between 3 preceding and current row)',
                   'avg(ic_sa) over (order by week_ending rows between 3 preceding and current row)') }} as cc_per_ic
from j
