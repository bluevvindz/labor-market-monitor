-- OEWS all-occupations employment (00-0000) for each area and year: the denominator that says how
-- much of an area's employment the published detailed-occupation counts cover (audit 19).
select year, area, area_title, area_type, tot_emp as employment_all
from {{ source('raw', 'oews_metro') }}
where lower(o_group) = 'total' and occ_code = '00-0000'
