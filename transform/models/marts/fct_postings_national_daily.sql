-- Indeed national job postings index (Feb 1 2020 = 100), daily, seasonally adjusted.
select cast(date as date) as date,
       max(case when variable = 'total postings' then index_sa end) as index_total,
       max(case when variable = 'new postings' then index_sa end) as index_new
from {{ ref('stg_indeed_postings') }}
group by 1
