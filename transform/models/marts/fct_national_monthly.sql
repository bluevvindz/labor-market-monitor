-- National monthly dashboard row: payrolls, JOLTS totals and CPS rates.
select month,
    max(case when series_id = 'CES0000000001' then value end) as payrolls_k,
    max(case when series_id = 'JTS000000000000000JOR' then value end) as openings_rate,
    max(case when series_id = 'JTS000000000000000HIR' then value end) as hires_rate,
    max(case when series_id = 'JTS000000000000000QUR' then value end) as quits_rate,
    max(case when series_id = 'JTS000000000000000LDR' then value end) as layoffs_rate,
    max(case when series_id = 'JTS000000000000000JOL' then value end) as openings_k,
    max(case when series_id = 'JTS000000000000000HIL' then value end) as hires_k,
    max(case when series_id = 'JTS000000000000000LDL' then value end) as layoffs_k,
    max(case when series_id = 'LNS14000000' then value end) as unemployment_rate,
    max(case when series_id = 'LNS14027662' then value end) as unemployment_rate_ba_plus,
    max(case when series_id = 'LNS14000012' then value end) as unemployment_rate_16_19,
    max(case when series_id = 'LNS14000036' then value end) as unemployment_rate_20_24,
    max(case when series_id = 'LNS14000089' then value end) as unemployment_rate_25_34,
    max(case when series_id = 'LNS14000060' then value end) as unemployment_rate_25_54,
    max(case when series_id = 'LNS11300000' then value end) as participation_rate,
    max(case when series_id = 'LNS12300060' then value end) as prime_age_epop
from {{ ref('stg_bls') }}
where freq = 'M' and program in ('ces', 'jolts', 'cps') and level = 0
group by 1
