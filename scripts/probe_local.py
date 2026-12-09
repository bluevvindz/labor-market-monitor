"""Temporary probe (deleted before merge). Prints aggregates of the new local marts."""
import os
import duckdb
c = duckdb.connect(os.environ["LMM_WAREHOUSE"], read_only=True)
Q = lambda s: print(c.execute(s).df().to_string(max_colwidth=60)[:5000])  # noqa: E731
for t in ["fct_local_state_monthly", "fct_local_metro_monthly", "fct_local_metros", "fct_local_metro_industry_latest",
          "fct_local_county_latest", "fct_local_county_eras", "fct_local_state_industry_monthly"]:
    print(t, c.execute(f"select count(*) from marts.{t}").fetchone())
print("== golden failures"); Q("select * from audit.assert_golden_figures")
print("== reconcile failures"); Q("select check_name, count(*) n, min(month), max(month), max(abs(ours/published-1)) from audit.assert_local_reconciles group by 1")
Q("select * from audit.assert_local_reconciles order by month desc limit 12")
print("== range failures"); Q("select * from audit.assert_local_rates_plausible limit 20"); Q("select * from audit.assert_local_jobs_plausible limit 20")
print("== metros without jobs or names"); Q("select count(*) filter (where jobs_k is null) no_jobs, count(*) filter (where unemployment_rate is null) no_ur, count(*) filter (where postings_index is not null) with_postings from marts.fct_local_metros")
Q("select * from marts.fct_local_metros where cbsa in ('41940','47900','12420','35620','42660','41860')")
print("== county latest summary"); Q("select month, count(*), avg(unemployment_rate), count(ur_year_ago), count(ur_2017_19_same_month) from marts.fct_local_county_latest group by 1")
print("== share of counties above their normal / above a year ago (labor-force weighted)")
Q("select sum(case when unemployment_rate > ur_2017_19_same_month then labor_force end)/sum(labor_force) above_normal, sum(case when unemployment_rate > ur_year_ago then labor_force end)/sum(labor_force) above_year_ago, count(*) filter (where unemployment_rate > ur_2017_19_same_month + 1) n_1pt_above from marts.fct_local_county_latest")
print("== states vs normal, latest"); Q("select abbr, month, unemployment_rate, round(ur_2017_19,2) normal, ur_year_ago from marts.fct_local_state_monthly where month = (select max(month) from marts.fct_local_state_monthly) order by unemployment_rate - ur_2017_19 desc limit 8")
print("== state jobs 1y, latest (SA)"); Q("with x as (select abbr, month, total_nonfarm, federal_government, lag(total_nonfarm,12) over (partition by fips order by month) p, lag(federal_government,12) over (partition by fips order by month) fp from marts.fct_local_state_industry_monthly) select abbr, month, total_nonfarm, round(100*(total_nonfarm/p-1),2) pct_1y, round(100*(federal_government/fp-1),1) fed_pct_1y from x where month=(select max(month) from x) order by pct_1y limit 6")
print("== era coverage (balanced)"); Q("select era_id, count(*), avg(unemployment_rate), min(months), max(months) from marts.fct_local_county_eras group by 1 order by 1")
print("== sa_missing by state"); Q("select abbr, sa_missing from marts.fct_local_state_industry_monthly where month=(select max(month) from marts.fct_local_state_industry_monthly) and sa_missing is not null")
print("== anomaly holds in new tables"); import json; a = json.load(open(os.environ["LMM_DATA_DIR"] + "/anomalies.json")) if os.path.exists(os.environ["LMM_DATA_DIR"] + "/anomalies.json") else {}
print([h for h in a.get("holds", []) if h.get("table") in ("laus_state", "laus_metro", "laus_county", "sae")][:20])
