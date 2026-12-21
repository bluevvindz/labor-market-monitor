-- LAUS metro estimates (not seasonally adjusted). As with counties, a month newer than the newest
-- month that BLS has published for at least half of the metros is left out until the full metro
-- release lands, so a few early areas never become the newest month for the whole map.
{{ complete_months(source('raw', 'laus_metro')) }}
