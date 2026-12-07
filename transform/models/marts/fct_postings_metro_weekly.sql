-- Indeed job postings index by metro (Feb 1 2020 = 100), weekly.
select cast(date as date) as week_ending, cbsa_code, metro, index_sa as postings_index
from {{ ref('stg_indeed_metro') }}
