-- Indeed job postings index by occupational sector (Feb 1 2020 = 100), weekly.
select cast(date as date) as week_ending, sector,
       max(case when variable = 'total postings' then index_sa end) as index_total,
       max(case when variable = 'new postings' then index_sa end) as index_new
from {{ ref('stg_indeed_sector') }}
group by 1, 2
