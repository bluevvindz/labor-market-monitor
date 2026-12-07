-- Share of US job postings that mention AI or GenAI terms (Indeed AI tracker), monthly means,
-- and what that share implies in points of the national postings index (Feb 2020 = 100).
-- "Mentions AI" is not the same as "an AI job": the tracker counts any posting using the terms.
with ai as (
    select {{ trunc_to('month', 'date') }} as month, avg(ai_share_pct) as ai_share_pct, count(*) as days
    from {{ ref('stg_indeed_ai') }} group by 1
), tot as (
    select {{ trunc_to('month', 'date') }} as month, avg(index_total) as postings_index
    from {{ ref('fct_postings_national_daily') }} group by 1
)
select ai.month, ai.ai_share_pct, ai.days, tot.postings_index,
       tot.postings_index * ai.ai_share_pct / 100 as ai_postings_points,
       tot.postings_index * (100 - ai.ai_share_pct) / 100 as non_ai_postings_points
from ai left join tot on tot.month = ai.month
