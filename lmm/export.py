"""Publish marts as a static, versioned data API under data/public/v1/.

Each dataset is written as JSON ({meta, data}) and CSV. The meta block carries the source,
licence/attribution, definitions and the latest period, so the site and anyone downloading the
files can cite and caveat it. manifest.json lists every dataset with its freshness.
"""
from __future__ import annotations

import json
import math
import os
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
            "attribution": "AI exposure scores: Eloundou et al. (2023), MIT licence"}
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
     "notes": ["rate_2017_19 is the industry's own 2017-2019 average, our 'normal' baseline."]},
    {"name": "state_monthly", "table": "fct_state_monthly", "order": "fips, month",
     "source": {**BLS, "also": INDEED}, "date_col": "month",
     "description": "By state: unemployment rate (LAUS), JOLTS state rates, Indeed postings index (Feb 2020 = 100).",
     "notes": ["State JOLTS moved from a monthly to an annual BLS release in 2026, so state openings, hires and layoffs stop at December 2025 until the next annual release.",
               "Values listed in suppressed_values are held for checking and left out (null here)."]},
    {"name": "suppressed_values", "table": "fct_suppressed_values", "order": "dataset, fips, month",
     "source": BLS, "date_col": "month",
     "description": "Published source values we hold back for checking, each reviewed by a person, with the reason. Each is null in its dataset."},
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
     "description": "Each metro area: jobs in detailed occupations and how exposed they are to AI (employment-weighted).",
     "notes": ["exposure_human_beta: share of the occupation's tasks that people rated an LLM could speed up by at least half (Eloundou et al. 2023, 'beta'). It measures exposure, not job loss: an exposed task can be helped rather than replaced.",
               "The scores were made in 2023 for GPT-4-era models and do not update.",
               "OEWS covers wage and salary jobs; it leaves out the self-employed and farm workers.",
               "Metro areas only; nonmetropolitan areas are left out.",
               "Employment counts only the cells BLS publishes; suppressed cells are missing, not zero."]},
    {"name": "productivity_quarterly", "table": "fct_productivity_quarterly", "order": "quarter_start",
     "source": BLS, "date_col": "quarter_start",
     "description": "Nonfarm business output, hours worked and labor productivity (indexes, 2017 = 100)."},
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


def write_dataset(spec: dict, df: pd.DataFrame, generated_at: str) -> dict:
    out = public_dir()
    dc = spec.get("date_col")
    latest = (_clean(pd.to_datetime(df[dc]).max()) if dc else (f"{int(df['year'].max())}-05-01" if "year" in df else None)) if len(df) else None
    meta = {"name": spec["name"], "description": spec["description"], "source": spec["source"],
            "notes": spec.get("notes", []), "rows": len(df), "latest_period": latest,
            "generated_at": generated_at, "schema_version": SCHEMA_VERSION, "columns": list(df.columns)}
    (out / f"{spec['name']}.json").write_text(json.dumps({"meta": meta, "data": records(df)}, separators=(",", ":")))
    df.to_csv(out / f"{spec['name']}.csv", index=False)
    return {k: meta[k] for k in ("name", "description", "rows", "latest_period")} | {"source": spec["source"]["name"]}


def export() -> dict:
    q = connect()
    generated_at = utcnow().isoformat()
    manifest = []
    for spec in DATASETS:
        df = q(f"select * from {spec.get('schema', 'marts')}.{spec['table']} order by {spec['order']}")
        manifest.append(write_dataset(spec, df, generated_at))
    (public_dir() / "manifest.json").write_text(json.dumps(
        {"generated_at": generated_at, "schema_version": SCHEMA_VERSION, "datasets": manifest}, indent=1))
    log.info("exported %s datasets", len(manifest))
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
               "sources": records(st)}
    (public_dir() / "status.json").write_text(json.dumps(payload, indent=1, default=str))
