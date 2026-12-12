"""Publish marts as a static, versioned data API under data/public/v1/.

Each dataset is written as JSON ({meta, data}) and CSV. The meta block carries the source,
licence/attribution, definitions and the latest period, so the site and anyone downloading the
files can cite and caveat it. manifest.json lists every dataset with its freshness.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any

import pandas as pd

from lmm.core import log, public_dir, utcnow
from lmm.load import target, warehouse_path

SCHEMA_VERSION = "1.0"

BLS = {"name": "U.S. Bureau of Labor Statistics", "url": "https://www.bls.gov/developers/",
       "license": "Public domain (U.S. government work)"}
INDEED = {"name": "Indeed Hiring Lab", "url": "https://github.com/hiring-lab/data",
          "license": "CC BY 4.0", "attribution": "Job postings data: Indeed Hiring Lab"}
OEWS = {"name": "U.S. Bureau of Labor Statistics, Occupational Employment and Wage Statistics",
        "url": "https://www.bls.gov/oes/", "license": "Public domain (U.S. government work)"}
EXPOSURE = {"name": "Eloundou, Manning, Mishkin and Rock (2023), GPTs are GPTs",
            "url": "https://github.com/openai/GPTs-are-GPTs", "license": "MIT",
            "attribution": "AI exposure scores: Eloundou et al. (2023), MIT licence",
            "license_file": "ai_exposure_occupation.LICENSE"}
DOL = {"name": "U.S. Department of Labor, Office of Unemployment Insurance", "url": "https://oui.doleta.gov/unemploy/claims.asp",
       "license": "Public domain (U.S. government work)"}
QCEW = {"name": "U.S. Bureau of Labor Statistics, Quarterly Census of Employment and Wages", "url": "https://www.bls.gov/cew/",
        "license": "Public domain (U.S. government work)"}
CENSUS_BFS = {"name": "U.S. Census Bureau, Business Formation Statistics", "url": "https://www.census.gov/econ/bfs/",
              "license": "Public domain (U.S. government work)"}
ATLANTA_FED = {"name": "Federal Reserve Bank of Atlanta, Wage Growth Tracker",
               "url": "https://www.atlantafed.org/en/research-and-data/data/wage-growth-tracker",
               "license": "Federal Reserve Bank of Atlanta terms of use: non-commercial reproduction with attribution",
               "attribution": "Wage Growth Tracker: Federal Reserve Bank of Atlanta",
               "terms_url": "https://www.atlantafed.org/en/terms-of-use",
               "terms_note": "The Bank's terms also ask that a copy of reproduced material be sent to its Public Affairs department."}
INDEED_AI = {"name": "Indeed Hiring Lab AI tracker", "url": "https://github.com/hiring-lab/ai-tracker",
             "license": "CC BY 4.0", "attribution": "AI tracker: Indeed Hiring Lab"}

DATASETS: list[dict[str, Any]] = [
    {"name": "industry_jobs_monthly", "table": "fct_industry_jobs_monthly", "order": "industry_code, month",
     "source": BLS, "date_col": "month",
     "description": "Payroll jobs by industry (Current Employment Statistics, seasonally adjusted), thousands.",
     "notes": ["level: 0 total, 1 supersector, 2 sector, 3 detailed industry.",
               "ai_group marks industries we group as 'tech_core' or 'ai_buildout'. The grouping is ours, not BLS's.",
               "pct_1y and pct_3y are null when a month in between is missing (e.g. a delayed release)."]},
    {"name": "jolts_monthly", "table": "fct_jolts_monthly", "order": "industry_code, measure, month",
     "source": BLS, "date_col": "month",
     "description": "Job openings, hires, quits and layoffs rates by industry (JOLTS, seasonally adjusted), percent.",
     "notes": ["rate_2017_19 is the industry's own 2017-2019 average, our pre-pandemic baseline (an unusually tight job market)."]},
    {"name": "state_monthly", "table": "fct_state_monthly", "order": "fips, month",
     "source": {**BLS, "also": INDEED}, "date_col": "month",
     "description": "By state: unemployment rate (LAUS), JOLTS state rates, Indeed postings index (Feb 2020 = 100).",
     "notes": ["State JOLTS moved from a monthly to an annual BLS release in 2026, so state openings, hires and layoffs stop at December 2025 until the next annual release.",
               "Values listed in suppressed_values are held for checking and left out (null here)."]},
    {"name": "suppressed_values", "table": "fct_suppressed_values", "order": "dataset, series_key, fips, month",
     "source": {**BLS, "also": INDEED}, "date_col": "month",
     "description": "Every published source value we hold back, one row per series, place and period, with its status and reason. Each is left out of its dataset.",
     "notes": ["status 'held automatically, not yet reviewed': the anomaly check (lmm/anomaly.py) held a value that moved far more than its series usually does. It is released when the next value confirms the move, the publisher revises it, or a person accepts it.",
               "status 'held after review': a person checked the value against the source and kept it out (transform/seeds/held_values.csv); a revision ends the hold.",
               "publisher names the source of the held value. A held month also leaves a gap in any rolling average that includes it.",
               "anomaly_holds.json lists the same automatic holds in the check's own format."]},
    {"name": "postings_sector_weekly", "table": "fct_postings_sector_weekly", "order": "sector, week_ending",
     "source": INDEED, "date_col": "week_ending",
     "description": "Indeed job postings index by occupational sector, Feb 1 2020 = 100, last reading of each week."},
    {"name": "postings_metro_weekly", "table": "fct_postings_metro_weekly", "order": "cbsa_code, week_ending",
     "source": INDEED, "date_col": "week_ending",
     "description": "Indeed job postings index by metro area, Feb 1 2020 = 100, last reading of each week."},
    {"name": "postings_national_daily", "table": "fct_postings_national_daily", "order": "date",
     "source": INDEED, "date_col": "date",
     "description": "Indeed national job postings index, Feb 1 2020 = 100, daily."},
    {"name": "ai_postings_monthly", "table": "fct_ai_postings_monthly", "order": "month",
     "source": INDEED_AI, "date_col": "month",
     "description": "Share of US job postings mentioning AI or GenAI terms, monthly mean.",
     "notes": ["A posting that mentions AI is not necessarily an AI job."]},
    {"name": "national_monthly", "table": "fct_national_monthly", "order": "month",
     "source": BLS, "date_col": "month",
     "description": "National payrolls, JOLTS totals and CPS unemployment and participation rates.",
     "notes": ["October 2025 CPS rates were never published because of the federal shutdown."]},
    {"name": "occupation_ai", "table": "fct_occupation_ai", "order": "occ_code",
     "source": {**OEWS, "also": EXPOSURE}, "date_col": None,
     "description": "Every detailed occupation: employment and median wage (OEWS, newest May and the year before) and its AI exposure score.",
     "notes": ["exposure_human_beta: share of the occupation's tasks that people rated an LLM could speed up by at least half (Eloundou et al. 2023, 'beta'). It measures exposure, not job loss: an exposed task can be helped rather than replaced.",
               "The scores were made in 2023 for GPT-4-era models and do not update.",
               "OEWS covers wage and salary jobs; it leaves out the self-employed and farm workers.",
               "exposure_quintile: 1 least to 5 most exposed group, each close to a fifth of all jobs by employment; occupations with the same score share a group.",
               "exposure_method: exact; aggregate when OEWS publishes only an aggregate code (scored as the plain average of the SOC codes it contains); related for a detailed code the exposure file lacks (scored as the plain average of related codes); all_other_proxy for 'All Other' codes, scored from the few named specialties under them.",
               "median_annual_wage is null where BLS publishes only an hourly wage (performers, in the current file), suppresses it, or tops it out ('#').",
               "OEWS pools three years of survey panels and BLS advises against using it as a time series; pct_1y is a rough guide only."]},
    {"name": "ai_exposure_groups", "table": "fct_ai_exposure_groups", "order": "exposure_quintile",
     "source": {**OEWS, "also": EXPOSURE}, "date_col": None,
     "description": "Jobs grouped into fifths by AI exposure: employment and average median wage, newest OEWS year.",
     "notes": ["exposure_human_beta: share of the occupation's tasks that people rated an LLM could speed up by at least half (Eloundou et al. 2023, 'beta'). It measures exposure, not job loss: an exposed task can be helped rather than replaced.",
               "The scores were made in 2023 for GPT-4-era models and do not update.",
               "OEWS covers wage and salary jobs; it leaves out the self-employed and farm workers.",
               "Fifths are weighted by employment; an occupation straddling a cut point goes wholly to the upper fifth.",
               "avg_median_wage leaves out jobs with no published median (pct_jobs_no_wage), such as performers paid by the hour."]},
    {"name": "metro_ai", "table": "fct_metro_ai", "order": "area",
     "source": {**OEWS, "also": EXPOSURE}, "date_col": None,
     "description": "Each metro area: jobs in detailed occupations and how exposed they are to AI (employment-weighted), with BLS's all-occupations total and the coverage of the detailed counts.",
     "notes": ["exposure_human_beta: share of the occupation's tasks that people rated an LLM could speed up by at least half (Eloundou et al. 2023, 'beta'). It measures exposure, not job loss: an exposed task can be helped rather than replaced.",
               "The scores were made in 2023 for GPT-4-era models and do not update.",
               "OEWS covers wage and salary jobs; it leaves out the self-employed and farm workers.",
               "employment and the exposure shares count only detailed occupations with published counts. employment_all is BLS's all-occupations total (OCC_CODE 00-0000); coverage_pct = jobs with a published count and a score / employment_all. pct_top_fifth_low and pct_top_fifth_high bound the most-exposed share of ALL jobs, assuming every unallocated job is outside (low) or inside (high) the most exposed fifth: a sensitivity range, not an estimate.",
               "Metro areas only; nonmetropolitan areas are left out.",
               "Employment counts only the cells BLS publishes; suppressed cells are missing, not zero."]},
    {"name": "productivity_quarterly", "table": "fct_productivity_quarterly", "order": "quarter_start",
     "source": BLS, "date_col": "quarter_start",
     "description": "Nonfarm business output, hours worked and labor productivity (indexes, 2017 = 100)."},
    {"name": "claims_weekly", "table": "fct_claims_weekly", "order": "week_ending",
     "source": DOL, "date_col": "week_ending",
     "description": "National unemployment insurance claims, weekly since 1967: new (initial) and continued claims, seasonally adjusted, with 4-week averages.",
     "notes": ["basis: 'dol_national' from DOL's national file; 'state_sum' for the latest weeks that file doesn't have yet, computed as the sum of the state reports divided by DOL's own seasonal factor and rounded to the thousand.",
               "ic_per_100k: new claims (4-week average) per 100,000 jobs covered by unemployment insurance.",
               "cc_per_ic: continued claims per new claim (4-week averages), a rough read on how long people stay on benefits.",
               "Claims count only people who apply and qualify for state benefits; many unemployed people don't."]},
    {"name": "claims_state_weekly", "table": "fct_claims_state_weekly", "order": "state, week_ending",
     "source": DOL, "date_col": "week_ending",
     "description": "Weekly unemployment insurance claims by state since 2017 (not seasonally adjusted), with 13-week averages against the same weeks of 2017-19.",
     "notes": ["iur: insured unemployment rate, continued claims / covered employment, percent. ic_per_100k: new claims per 100,000 covered jobs.",
               "Continued claims in a row reflect the week before the row's week, as DOL reports them.",
               "States differ in who qualifies and for how long, so compare a state with its own past, not with other states."]},
    {"name": "qcew_areas_quarterly", "table": "fct_qcew_areas_quarterly", "order": "area_type, area_fips, ownership, quarter_start",
     "source": QCEW, "date_col": "quarter_start",
     "description": "Jobs and average weekly pay for the U.S., states and metro areas, quarterly since 2017 (QCEW).",
     "notes": ["employment is the third month of the quarter. emp_pct_1y and wage_pct_1y are BLS's over-the-year changes.",
               "Wages include bonuses and exercised stock options, so pay can jump in quarters when stock vests.",
               "QCEW counts jobs covered by unemployment insurance (about 95% of jobs); it leaves out most self-employed people."]},
    {"name": "qcew_county_quarterly", "table": "fct_qcew_county_quarterly", "order": "fips, quarter_start",
     "source": QCEW, "date_col": "quarter_start",
     "description": "Jobs and average weekly pay for every county, quarterly since 2019 (QCEW).",
     "notes": ["Small counties can swing with one employer; read changes with the job count beside them."]},
    {"name": "business_applications_monthly", "table": "fct_business_applications_monthly", "order": "geo, month",
     "source": CENSUS_BFS, "date_col": "month",
     "description": "Applications to start a business (for an employer ID), seasonally adjusted, U.S. and states, monthly.",
     "notes": ["An application is intent, not a business. with_planned_wages counts applications that name a date to start paying wages; high_propensity is Census's model of applications likely to become employers."]},
    {"name": "wage_growth_monthly", "table": "fct_wage_growth_monthly", "order": "smoothing, series, month",
     "source": ATLANTA_FED, "date_col": "month",
     "description": "Median 12-month growth in hourly pay of the same workers a year apart, by group (Atlanta Fed Wage Growth Tracker), percent.",
     "notes": ["'Switcher premium' is ours: job switchers minus job stayers, 3-month averages.",
               "Reproduced under the Federal Reserve Bank of Atlanta's terms: non-commercial use with attribution."]},
    {"name": "labor_slack_monthly", "table": "fct_labor_slack_monthly", "order": "month",
     "source": BLS, "date_col": "month",
     "description": "Slack and pay beyond the headline rate: U-6, part time for economic reasons, long-term unemployed share, prime-age participation and employment, real hourly pay, CPI.",
     "notes": ["real_ahe: BLS average hourly earnings of private employees in 1982-84 dollars (deflated by CPI-U).",
               "October 2025 CPS and CPI were never published because of the federal shutdown."]},
    {"name": "local_state_monthly", "table": "fct_local_state_monthly", "order": "fips, month",
     "source": BLS, "date_col": "month",
     "description": "By state: unemployment rate, labor force, employed, unemployed, participation and employment-population ratio (LAUS, seasonally adjusted), monthly since 2000.",
     "notes": ["ur_2017_19 is the state's own 2017-2019 average rate, our pre-pandemic baseline (an unusually tight job market).",
               "October 2025 is missing: the household survey was not collected during the federal shutdown.",
               "The newest month is preliminary (preliminary = true) and is revised the next month."]},
    {"name": "local_state_industry_monthly", "table": "fct_local_state_industry_monthly", "order": "fips, month",
     "source": BLS, "date_col": "month",
     "description": "By state: payroll jobs by supersector, thousands (Current Employment Statistics, State and Metro Area), monthly since 2000.",
     "notes": ["Seasonally adjusted where BLS publishes the series; industry codes listed in sa_missing are unadjusted for that state.",
               "Some small states publish mining, logging and construction combined (mining_logging_construction).",
               "State totals are estimated separately and do not add up exactly to the national CES total."]},
    {"name": "local_metro_monthly", "table": "fct_local_metro_monthly", "order": "cbsa, month",
     "columns": ["cbsa", "month", "unemployment_rate", "labor_force", "jobs_k", "jobs_sa", "jobs_nsa_k", "preliminary"],
     "source": BLS, "date_col": "month",
     "description": "By metro area (CBSA code): unemployment rate and labor force (LAUS, NOT seasonally adjusted) and payroll jobs (State and Metro Area CES, thousands), monthly since 2000.",
     "notes": ["Unemployment for metros is published only unadjusted: compare a month with the same month a year earlier, not with the month before.",
               "jobs_k is seasonally adjusted where BLS publishes it (jobs_sa = true); jobs_nsa_k is the unadjusted series.",
               "Names and the newest readings are in local_metros."]},
    {"name": "local_metros", "table": "fct_local_metros", "order": "cbsa",
     "source": {**BLS, "also": INDEED}, "date_col": "ur_month",
     "description": "One row per metro area: newest unemployment rate (vs a year earlier and its 2017-19 average for that month), payroll jobs and their change over a year, and the Indeed job postings index (Feb 1 2020 = 100).",
     "notes": ["Indeed postings cover the larger metros only; postings data: Indeed Hiring Lab, CC BY 4.0."]},
    {"name": "local_metro_industries", "table": "fct_local_metro_industry_latest", "order": "cbsa, industry_code",
     "source": BLS, "date_col": "month",
     "description": "By metro area: payroll jobs by industry in the newest month (thousands, NOT seasonally adjusted), with the change from a year earlier and from the same month of 2019.",
     "notes": ["Industry codes are CES supersector codes (00000000 total nonfarm, 90910000 federal government, ...)."]},
    {"name": "local_county_latest", "table": "fct_local_county_latest", "order": "fips",
     "source": BLS, "date_col": "month",
     "description": "By county (5-digit FIPS): newest monthly unemployment rate and labor force (LAUS, NOT seasonally adjusted), a year earlier, and the county's own 2017-19 average for the same calendar month.",
     "notes": ["Small counties swing a lot; weigh them by labor_force.", "The newest month is preliminary."]},
    {"name": "local_county_eras", "table": "fct_local_county_eras", "order": "fips, start_month",
     "source": BLS, "date_col": "end_month",
     "description": "By county: average unemployment rate in each era (eras dataset) and over the last 12 months, from monthly LAUS estimates.",
     "notes": ["An era is published only when the county has (nearly) every month of it; the shutdown gap of October 2025 is left out, not filled."]},
    {"name": "state_underutilization", "table": "fct_state_underutilization", "order": "fips, period_end",
     "source": {"name": "U.S. Bureau of Labor Statistics, Alternative Measures of Labor Underutilization for States",
                "url": "https://www.bls.gov/lau/stalt.htm"}, "date_col": "period_end",
     "description": "Six measures of labor underutilization (U-1 to U-6) for every state, DC and the U.S., as 4-quarter averages ending in period_end, since 2003, with each area's 2017-19 average.",
     "notes": ["U-3 is the official unemployment rate. U-6 also counts people who want a job and looked in the past year but not the past 4 weeks (including those who gave up because they think no jobs are available), and part-timers who want full-time work.",
               "Each value averages the 4 quarters ending in period_end: state survey samples are too small for single months.",
               "Windows that include October 2025 average 11 months (excludes_oct_2025 = 1): no survey was taken that month (federal shutdown).",
               "U.S. rows sum the states' counts, as BLS builds its 'Total, all states' row. These come straight from the survey, so U-3 here differs a little from the modeled state unemployment rates elsewhere on the site."]},
    {"name": "county_industry_latest", "table": "fct_county_industry_latest", "order": "area_type, fips, industry_code",
     "source": QCEW, "date_col": "quarter_start",
     "description": "Private jobs and average weekly pay by industry (supersector) for every county, each state and the U.S., newest quarter (QCEW), with each industry's share of the area's private jobs, BLS's location quotient (lq), and changes against a year earlier and the same quarter of 2019.",
     "notes": ["suppressed = true: BLS hides the cell to protect an employer's confidentiality. employment and pay are then empty, never zero.",
               "employment is the third month of the quarter. Changes are computed from levels, so an employer that moved its reporting county or industry shows up as a change even when no jobs were gained or lost; BLS's own published changes adjust for that.",
               "share = the industry's share of the area's private jobs (0-1). lq = BLS's published location quotient (1.0 = same concentration as the U.S.).",
               "DC: BLS hides DC's county-level industry cells, so the DC county row repeats DC's state figures (the same place).",
               "Pay includes bonuses and exercised stock options, so it can jump in quarters when stock vests."]},
    # The full quarterly history (fct_county_industry_quarterly) is not exported: as CSV and JSON it is
    # 113 MB and 243 MB, over GitHub's 100 MB file limit, so the data-branch push failed (Dec 9 2026).
    {"name": "eras", "table": "eras", "schema": "reference", "order": "start_month",
     "source": {"name": "Labor Market Monitor (our definitions; recession dates from NBER)",
                "url": "https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions"},
     "date_col": "start_month",
     "description": "The eras every chart and test is split by: recessions and labor-market regimes."},
    {"name": "data_dates", "table": "fct_data_dates", "order": "source, dataset",
     "source": {**BLS, "also": INDEED}, "date_col": "latest_period",
     "description": "Latest period available in each dataset."},
]


def connect():
    if target() == "neon":
        import psycopg2
        conn = psycopg2.connect(os.environ["NEON_DATABASE_URL"])
        return lambda sql: pd.read_sql_query(sql, conn)
    import duckdb
    con = duckdb.connect(str(warehouse_path()), read_only=True)
    return lambda sql: con.execute(sql).df()


def _clean(v):
    if v is None or v is pd.NaT or v is pd.NA:
        return None  # pd.NaT has .isoformat() and would be written as the string "NaT"
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None  # never write NaN/Infinity to JSON (playbook section 5)
        return round(v, 6) if abs(v) < 1e6 else round(v, 2)
    if hasattr(v, "isoformat"):
        return v.isoformat()[:10] if not hasattr(v, "hour") or str(v)[11:19] == "00:00:00" else v.isoformat()
    if hasattr(v, "item"):
        return _clean(v.item())
    if v is pd.NA:
        return None
    return v


def records(df: pd.DataFrame) -> list[dict]:
    return [{k: _clean(v) for k, v in row.items()} for row in df.to_dict(orient="records")]


MAX_FILE_BYTES = 90_000_000

SEEDS = Path(__file__).resolve().parent.parent / "transform" / "seeds"
NOT_PUBLIC_DOMAIN = ("CC BY", "MIT", "terms of use")


def notice_text(source: dict) -> str | None:
    """Credits and licence text that must travel with a file built from a non-public-domain source.
    Lists what the source's terms ask for; it is not a statement that any permission was granted."""
    parts = [s for s in (source, source.get("also")) if s and any(k in s.get("license", "") for k in NOT_PUBLIC_DOMAIN)]
    if not parts:
        return None
    out = ["Labor Market Monitor (jobs.secondorderdata.com) builds this file wholly or partly from the sources below.",
           "Reuse of their parts is governed by their own terms.", ""]
    for s in parts:
        out += [f"Source: {s['name']}", f"URL: {s['url']}", f"Licence or terms: {s['license']}"]
        if s.get("attribution"):
            out.append(f"Credit: {s['attribution']}")
        if s.get("terms_url"):
            out.append(f"Terms: {s['terms_url']}")
        if s.get("terms_note"):
            out.append(s["terms_note"])
        if s.get("license_file"):
            out += ["", (SEEDS / s["license_file"]).read_text().strip()]
        out.append("")
    return "\n".join(out)



def write_dataset(spec: dict, df: pd.DataFrame, generated_at: str) -> dict:
    out = public_dir()
    dc = spec.get("date_col")
    latest = (_clean(pd.to_datetime(df[dc]).max()) if dc else (f"{int(df['year'].max())}-05-01" if "year" in df else None)) if len(df) else None
    meta = {"name": spec["name"], "description": spec["description"], "source": spec["source"],
            "notes": spec.get("notes", []), "rows": len(df), "latest_period": latest,
            "generated_at": generated_at, "schema_version": SCHEMA_VERSION, "columns": list(df.columns)}
    notice = notice_text(spec["source"])
    if notice:
        # audit 30: the CSV has no room for notices without breaking parsers, so a NOTICE file sits beside
        # it and both files name it; the JSON carries the same text in meta
        meta["notice_file"] = f"{spec['name']}.NOTICE.txt"
        meta["notice"] = notice
        (out / meta["notice_file"]).write_text(notice)
    (out / f"{spec['name']}.json").write_text(json.dumps({"meta": meta, "data": records(df)}, separators=(",", ":")))
    df.to_csv(out / f"{spec['name']}.csv", index=False)
    # GitHub refuses files over 100 MB, and a refused data-branch push publishes nothing (Dec 9 2026):
    # fail here, naming the dataset, instead.
    for ext in ("json", "csv"):
        size = (out / f"{spec['name']}.{ext}").stat().st_size
        if size > MAX_FILE_BYTES:
            raise ValueError(f"export {spec['name']}.{ext} is {size / 1e6:.0f} MB, over the {MAX_FILE_BYTES / 1e6:.0f} MB limit "
                             "(GitHub rejects files over 100 MB); export less of it")
    return ({k: meta[k] for k in ("name", "description", "rows", "latest_period")} | {"source": spec["source"]["name"]}
            | ({"notice_file": meta["notice_file"]} if "notice_file" in meta else {}))


def export() -> dict:
    q = connect()
    generated_at = utcnow().isoformat()
    manifest = []
    for spec in DATASETS:
        cols = ", ".join(spec["columns"]) if spec.get("columns") else "*"  # large tables publish a narrower set
        df = q(f"select {cols} from {spec.get('schema', 'marts')}.{spec['table']} order by {spec['order']}")
        manifest.append(write_dataset(spec, df, generated_at))
    # values the anomaly check is holding for review (lmm/anomaly.py), so the Data page can list them
    from lmm.anomaly import load_state
    holds = [{k: h.get(k) for k in ("id", "table", "column", "key", "period", "value", "previous", "ratio", "first_flagged")}
             for h in load_state().get("holds", [])]
    (public_dir() / "anomaly_holds.json").write_text(json.dumps({"generated_at": generated_at, "holds": holds}, indent=1, default=str))
    (public_dir() / "manifest.json").write_text(json.dumps(
        {"generated_at": generated_at, "schema_version": SCHEMA_VERSION, "datasets": manifest}, indent=1))
    log.info("exported %s datasets", len(manifest))
    # audit 19: how much of each big metro's jobs the detailed OEWS counts cover (the /ai ranking needs >= 95%)
    try:
        cov = q("select coverage_pct from marts.fct_metro_ai where employment >= 100000 and coverage_pct is not null")["coverage_pct"]
        if len(cov):
            log.info("metro_ai coverage, %s metros with 100k+ jobs counted: median %.1f%%, 10th pct %.1f%%, >=95%%: %s, >=90%%: %s",
                     len(cov), cov.median(), cov.quantile(0.1), int((cov >= 95).sum()), int((cov >= 90).sum()))
    except Exception as e:  # a log line only; never block the export
        log.warning("metro_ai coverage summary skipped: %s", e)
    return {"datasets": len(manifest), "rows": sum(m["rows"] for m in manifest)}


def write_status(report: dict) -> None:
    """Always written, even when the publish gate blocks the export, so the site can say the data
    is held at the last good version and why."""
    from lmm.load import read_state_table

    st = read_state_table()
    payload = {"generated_at": utcnow().isoformat(), "run_status": report.get("status"),
               "published": report.get("published"), "gate": report.get("gate"),
               "dbt": {k: report.get("dbt", {}).get(k) for k in ("models", "tests", "passed")}
               | {"errors": len(report.get("dbt", {}).get("errors", [])),
                  "warnings": len(report.get("dbt", {}).get("warnings", []))},
               "sources": records(st),
               # sources whose newest data is older than expected, or whose fetch keeps failing (cli.stale_sources):
               # the site shows these as late next to the data date, instead of only alerting (audit 21)
               "stale": [{k: s.get(k) for k in ("source", "reason", "last_data_date", "data_age_days", "max_data_age_days",
                                                "hours_since_success", "stale_after_hours")} for s in report.get("stale", [])]}
    (public_dir() / "status.json").write_text(json.dumps(payload, indent=1, default=str))
