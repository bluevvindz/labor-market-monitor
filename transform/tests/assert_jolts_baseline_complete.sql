-- Every national industry series that covers 2017-19 must have all 36 baseline months; a gap
-- would make "normal" an average of a different period.
select industry_code, measure, base_months
from {{ ref('fct_jolts_monthly') }}
where base_months is not null and base_months <> 36
group by 1, 2, 3
