-- Warning only: every window should have all 50 states and DC (the U.S. sum needs all 51). The source
-- refuses a newest window that is short; an older one short of a state shows here without blocking
-- the site.
{{ config(severity='warn') }}
select month, count(*) as areas
from {{ ref('stg_stalt') }}
group by month
having count(*) <> 51
