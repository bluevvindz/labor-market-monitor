-- Warning only: counties with at least 10,000 jobs in an industry whose year-over-year change from
-- levels is beyond -60%/+150%. One employer moving its reporting county or industry produces such
-- swings with no real job change (BLS's own published changes adjust for it; levels can't), so these
-- are listed in the run report for a look, never a reason to block publishing.
{{ config(severity='warn') }}
select fips, industry_code, quarter_start, employment, emp_1y_ago, emp_pct_1y
from {{ ref('fct_county_industry_quarterly') }}
where area_type = 'county' and least(employment, emp_1y_ago) >= 10000 and (emp_pct_1y < -60 or emp_pct_1y > 150)
