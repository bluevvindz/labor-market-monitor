-- fct_claims_weekly fills the newest weeks as (state sum) / (DOL seasonal factor) x 100, rounded to
-- the thousand. That is DOL's own formula only while its factors are multiplicative. On every week of
-- DOL's national file since 2010 (outside 2020-21, when DOL switched to additive factors), the
-- formula applied to DOL's unadjusted number must give DOL's adjusted number within 0.6% (rounding).
-- If DOL changes method again, this fails before a wrong state-sum figure is published.
select week_ending, ic_nsa, ic_sf, ic_sa, round(ic_nsa / ic_sf * 100 / 1000) * 1000 as ic_formula,
       cc_nsa, cc_sf, cc_sa, round(cc_nsa / cc_sf * 100 / 1000) * 1000 as cc_formula
from {{ ref('stg_claims_national') }}
where week_ending >= date '2010-01-01'
  and not (week_ending between date '2020-03-01' and date '2021-12-31')
  and ((ic_sf > 0 and ic_sa > 0 and abs(round(ic_nsa / ic_sf * 100 / 1000) * 1000 / ic_sa - 1) > 0.006)
    or (cc_sf > 0 and cc_sa > 0 and abs(round(cc_nsa / cc_sf * 100 / 1000) * 1000 / cc_sa - 1) > 0.006))
