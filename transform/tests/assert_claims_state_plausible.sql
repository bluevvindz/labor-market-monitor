-- State weekly claims. Outside the pandemic (Mar 2020 to Jun 2021) a state's insured unemployment
-- rate above 8% or more than 2,500 new claims per 100,000 covered jobs in a week would be a unit or
-- parsing error (pre-2020 peaks: about 6% in 2009, and seasonal shutdown weeks near 1,500).
-- Puerto Rico and the Virgin Islands are left out of the bounds: their covered employment is small and
-- reports are irregular.
select state, week_ending, iur, ic_per_100k from {{ ref('fct_claims_state_weekly') }}
where state not in ('PR', 'VI')
  and ((week_ending not between date '2020-03-01' and date '2021-06-30' and (iur > 8 or ic_per_100k > 2500))
       or iur > 40 or ic_per_100k > 20000)
