-- The exposure scores use 2019 O*NET-SOC codes; OEWS uses SOC 2018. Nearly every job should match.
-- Aggregate OEWS codes are matched by SOC group (see fct_occupation_ai). If less than 97% of
-- employment gets a score, a code change has broken the join.
select sum(case when exposure_human_beta is not null then employment else 0 end) / sum(employment) as scored_share
from {{ ref('fct_occupation_ai') }}
having sum(employment) > 0 and sum(case when exposure_human_beta is not null then employment else 0 end) / sum(employment) < 0.97
