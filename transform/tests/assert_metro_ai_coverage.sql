-- Audit 19 (Dec 2026): the all-occupations total is the denominator of coverage, never added to its
-- parts. Detailed counts can't exceed the total (beyond rounding), coverage is a share, and the
-- sensitivity range brackets the share of all jobs.
select area, employment, employment_all, coverage_pct, pct_top_fifth_low, pct_top_fifth_high
from {{ ref('fct_metro_ai') }}
where employment_all is not null
  and (employment_all <= 0
       or employment > employment_all * 1.01
       or coverage_pct < 0 or coverage_pct > 101
       or pct_top_fifth_low > pct_top_fifth_high
       or pct_top_fifth_low < 0 or pct_top_fifth_high > 100.5)
