-- Weekly unemployment insurance claims by state (DOL ETA 539, not seasonally adjusted), since 2017.
-- Seasonality is handled by comparing each week's 13-week average with the same weeks of 2017-19.
--   iur: continued claims / covered employment (insured unemployment rate), percent
--   ic_per_100k: new claims per 100,000 covered jobs
-- Continued claims in a row reflect the week before (reflect_week), as DOL reports them.
with s as (
    select c.state, st.fips, st.name, c.week_ending, c.initial_claims, c.continued_claims, c.covered_emp,
           100 * {{ safe_div('c.continued_claims', 'c.covered_emp') }} as iur,
           100000 * {{ safe_div('c.initial_claims', 'c.covered_emp') }} as ic_per_100k,
           -- ISO week; week 53 (2020, 2026) uses week 52's baseline, which 2017-19 have
           least(cast(extract(week from c.week_ending) as integer), 52) as woy
    from {{ ref('stg_claims_state') }} c
    left join {{ ref('states') }} st on st.abbr = c.state
    where c.week_ending >= date '2016-01-01'
), r as (
    select s.*,
           avg(iur) over w as iur_13wk,
           avg(ic_per_100k) over w as ic_per_100k_13wk,
           count(iur) over w as n_13wk
    from s
    window w as (partition by state order by week_ending rows between 12 preceding and current row)
), base as (
    select state, woy, avg(iur_13wk) as iur_13wk_2017_19, avg(ic_per_100k_13wk) as ic_per_100k_13wk_2017_19
    from r where week_ending between date '2017-01-01' and date '2019-12-31' and n_13wk = 13
    group by 1, 2
)
select r.state, r.fips, r.name, r.week_ending, r.initial_claims, r.continued_claims, r.covered_emp,
       r.iur, r.ic_per_100k,
       case when r.n_13wk = 13 then r.iur_13wk end as iur_13wk,
       case when r.n_13wk = 13 then r.ic_per_100k_13wk end as ic_per_100k_13wk,
       b.iur_13wk_2017_19, b.ic_per_100k_13wk_2017_19
from r left join base b on b.state = r.state and b.woy = r.woy
where r.week_ending >= date '2017-01-01'
