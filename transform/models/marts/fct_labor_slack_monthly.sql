-- Slack and pay measures the headline unemployment rate hides (BLS CPS and CES, seasonally adjusted).
--   u6_rate: unemployed + marginally attached + part time for economic reasons (BLS U-6), percent
--   part_time_econ_k: working part time because they can't find full-time work, thousands
--   long_term_share: share of the unemployed looking 27 weeks or longer, percent
--   prime_lfpr: labor force participation, ages 25-54, percent
--   real_ahe: average hourly earnings, private, in 1982-84 dollars (BLS deflates by CPI-U)
--   cpi: CPI-U, all items, seasonally adjusted
with p as (
    select month,
           max(case when series_id = 'LNS13327709' then value end) as u6_rate,
           max(case when series_id = 'LNS12032194' then value end) as part_time_econ_k,
           max(case when series_id = 'LNS13025703' then value end) as long_term_share,
           max(case when series_id = 'LNS11300060' then value end) as prime_lfpr,
           max(case when series_id = 'LNS12300060' then value end) as prime_epop,
           max(case when series_id = 'CES0500000013' then value end) as real_ahe,
           max(case when series_id = 'CUSR0000SA0' then value end) as cpi
    from {{ ref('stg_bls') }}
    where series_id in ('LNS13327709', 'LNS12032194', 'LNS13025703', 'LNS11300060', 'LNS12300060', 'CES0500000013', 'CUSR0000SA0')
    group by 1
)
-- a year-earlier value is matched by date, not by row position, because Oct 2025 is missing
-- (federal shutdown): a 12-row lag would compare with the wrong month for a year after the gap
select p.month, p.u6_rate, p.part_time_econ_k, p.long_term_share, p.prime_lfpr, p.prime_epop, p.real_ahe, p.cpi,
       100 * ({{ safe_div('p.real_ahe', 'y.real_ahe') }} - 1) as real_ahe_pct_1y,
       100 * ({{ safe_div('p.cpi', 'y.cpi') }} - 1) as cpi_pct_1y
from p left join p y on y.month = {{ add_months('p.month', -12) }}
