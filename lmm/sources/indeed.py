"""Indeed Hiring Lab job postings indexes and AI tracker (CC BY 4.0).

Source repos: github.com/hiring-lab/data (postings index, Feb 1 2020 = 100, seasonally adjusted,
7-day trailing average, daily) and github.com/hiring-lab/ai-tracker (share of postings that mention
AI or GenAI terms). Indeed re-estimates seasonal factors, so each run replaces the stored copy with
the latest full vintage instead of upserting. Attribution "Indeed Hiring Lab" goes on every chart.

Metro data is daily for ~590 metros; we keep the last observation of each ISO week to keep
the public data branch small. Sectors and states are thinned the same way; the national index stays daily.
"""
from __future__ import annotations

import io

import pandas as pd

from lmm.core import Http, SourceError, SourceResult, raw_dir, utcnow, write_parquet

BASE = "https://raw.githubusercontent.com/hiring-lab/{repo}/master/{path}"
FILES = {
    "indeed_postings": ("data", "US/aggregate_job_postings_US.csv"),
    "indeed_sector": ("data", "US/job_postings_by_sector_US.csv"),
    "indeed_state": ("data", "US/state_job_postings_us.csv"),
    "indeed_metro": ("data", "US/metro_job_postings_us.csv"),
    "indeed_ai": ("ai-tracker", "AI_posting.csv"),
}


def fetch_csv(http: Http, repo: str, path: str) -> pd.DataFrame:
    r = http.get(BASE.format(repo=repo, path=path), timeout=180)
    df = pd.read_csv(io.BytesIO(r.content))
    if df.empty:
        raise SourceError(f"Indeed {path}: empty file")
    return df


def weekly(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Keep the last observation of each ISO week per group."""
    d = pd.to_datetime(df["date"])
    wk = d.dt.strftime("%G-%V")
    out = df.assign(_d=d, _wk=wk).sort_values("_d").groupby(by + ["_wk"], as_index=False).tail(1)
    return out.drop(columns=["_d", "_wk"])


def run(cfg: dict, http: Http) -> SourceResult:
    fetched_at = utcnow().isoformat()
    detail, rows, last = {}, 0, None

    agg = fetch_csv(http, *FILES["indeed_postings"])
    agg = agg.rename(columns={"indeed_job_postings_index_SA": "index_sa", "indeed_job_postings_index_NSA": "index_nsa"})
    agg = agg[["date", "variable", "index_sa", "index_nsa"]]

    sec = fetch_csv(http, *FILES["indeed_sector"])
    sec = sec.rename(columns={"indeed_job_postings_index": "index_sa", "display_name": "sector"})
    sec = weekly(sec[["date", "variable", "sector", "index_sa"]], ["variable", "sector"])

    st = fetch_csv(http, *FILES["indeed_state"])
    st = st.rename(columns={"indeed_job_postings_index": "index_sa"})
    st = weekly(st[["date", "state", "index_sa"]], ["state"])
    st["state"] = st["state"].str.upper()

    me = fetch_csv(http, *FILES["indeed_metro"])
    me = me.rename(columns={"indeed_job_postings_index": "index_sa"})
    me = weekly(me[["date", "metro", "cbsa_code", "index_sa"]], ["cbsa_code"])

    ai = fetch_csv(http, *FILES["indeed_ai"])
    ai = ai[ai["jobcountry"] == "US"].rename(columns={"AI_share_postings": "ai_share_pct"})[["date", "ai_share_pct"]]

    for table, df in {"indeed_postings": agg, "indeed_sector": sec, "indeed_state": st,
                      "indeed_metro": me, "indeed_ai": ai}.items():
        df = df.assign(fetched_at=fetched_at)
        write_parquet(df.reset_index(drop=True), raw_dir(table) / f"{table}.parquet")
        detail[table] = {"rows": len(df), "last": str(df["date"].max())}
        rows += len(df)
        last = max(last or "", str(agg["date"].max()))
    return SourceResult(rows=rows, detail=detail, last_data_date=last)
