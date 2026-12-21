-- LAUS county estimates (not seasonally adjusted). BLS publishes the full county set with its metro
-- release, about two weeks after the state release. On state-release day the county file already
-- carries the newest month for the handful of counties BLS models directly as "selected substate
-- areas" (Los Angeles County, Miami-Dade), so for those two weeks the newest month holds 2 counties
-- out of 3,221. A month newer than the newest complete month (at least half of the counties) is left
-- out until the full set lands; it would otherwise become the county map's "latest" month and break
-- the county-to-state reconciliation. Gaps inside the history stay as published (Oct 2025, when only
-- Puerto Rico's own estimates exist, is older than the newest complete month and is kept).
{{ complete_months(source('raw', 'laus_county')) }}
