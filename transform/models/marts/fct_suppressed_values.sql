-- Published values we hold back because they are implausible on their face. A held value is set to
-- null in the marts that use it and listed here with the reason, so the site can say so and the
-- rest keeps updating. Tests cap how many can be held: a unit or parsing error would hit many rows
-- and must still block the publish.
--
-- State layoffs rate above 10% of jobs in a month, outside the March-May 2020 lockdown (when BLS
-- published real rates up to 17.3%). Example: Idaho, December 2025, 10.9% (96,000 layoffs, against
-- 39,000 in November), the last month before state JOLTS moved to an annual release.
select 'state_monthly' as dataset, b.industry_code as fips, st.name as place, b.month, 'layoffs_rate' as measure, b.value,
       'State layoffs above 10% of jobs in one month outside the 2020 lockdown; held as implausible' as reason
from {{ ref('stg_bls') }} b
left join {{ ref('states') }} st on st.fips = b.industry_code
where program = 'jolts_state' and measure = 'layoffs_rate' and value > 10
  and not (b.month between date '2020-03-01' and date '2020-05-01')
