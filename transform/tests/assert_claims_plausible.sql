-- National weekly claims within the range history allows. Before 2020 the record was 695,000 new
-- claims (Oct 1982) and 6.6 million continued claims (May 2009); the pandemic (Mar 2020 to Jun 2021)
-- reached 6.1 million and 23 million. Outside that window a value beyond the pre-pandemic record is a
-- parsing or unit error; inside it, only beyond the pandemic peak.
select week_ending, ic_sa, cc_sa, basis from {{ ref('fct_claims_weekly') }}
where (week_ending not between date '2020-03-01' and date '2021-06-30'
       and (ic_sa not between 100000 and 750000 or cc_sa not between 500000 and 7000000))
   or ic_sa > 7500000 or cc_sa > 25000000
