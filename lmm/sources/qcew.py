"""BLS Quarterly Census of Employment and Wages (QCEW): jobs and pay for every county, metro area
and state, from unemployment-insurance tax records. Public domain.

Open data API: data.bls.gov/cew/data/api/{year}/{qtr}/industry/10.csv holds every area's total
(all industries) for one quarter. We keep the U.S., states, metro areas (MSAs) and counties, for all
ownerships combined, plus private and federal government for the U.S., states and metros.
Published about five to six months after the quarter ends, and revised over the following quarters,
so each run re-reads the last REVISE quarters and looks for the next one. The first run backfills
from START_YEAR. area_titles.csv names the areas.

Employment is the third month of the quarter (month3_emplvl), the level BLS's own over-the-year
changes use. Wages include bonuses and exercised stock options, so pay can jump in quarters when
stock vests (notably in Silicon Valley).
"""
from __future__ import annotations

import datetime as dt
import io

import pandas as pd

from lmm.core import Http, SourceError, SourceResult, raw_dir, upsert_parquet, utcnow, write_parquet

URL = "https://data.bls.gov/cew/data/api/{y}/{q}/industry/10.csv"
TITLES_URL = "https://data.bls.gov/cew/doc/titles/area/area_titles.csv"
START_YEAR = 2014
REVISE = 5
# agglvl_code: 10 U.S. total, 11 U.S. by ownership, 50/51 state, 40/41 MSA, 70 county (total only)
KEEP_LEVELS = {10: "us", 11: "us", 50: "state", 51: "state", 40: "msa", 41: "msa", 70: "county"}
KEEP_OWN = {0: "total", 5: "private", 1: "federal"}
COLS = ["area_fips", "own_code", "agglvl_code", "year", "qtr", "disclosure_code", "qtrly_estabs",
        "month1_emplvl", "month2_emplvl", "month3_emplvl", "total_qtrly_wages", "avg_wkly_wage",
        "oty_month3_emplvl_pct_chg", "oty_avg_wkly_wage_pct_chg"]
KEYS = ["area_fips", "own_code", "year", "qtr"]


def quarters(start: tuple[int, int], end: tuple[int, int]):
    y, q = start
    while (y, q) <= end:
        yield y, q
        y, q = (y + 1, 1) if q == 4 else (y, q + 1)


def fetch_quarter(http: Http, y: int, q: int) -> pd.DataFrame | None:
    r = http.get(URL.format(y=y, q=q), timeout=300, ok_statuses=(200, 404))
    if r.status_code == 404 or not r.content.strip():
        return None
    df = pd.read_csv(io.BytesIO(r.content), dtype={"area_fips": str, "disclosure_code": str}, low_memory=False)
    missing = [c for c in COLS if c not in df.columns]
    if missing:
        raise SourceError(f"QCEW {y}Q{q}: columns changed, missing {missing}")
    df = df[df["agglvl_code"].isin(KEEP_LEVELS) & df["own_code"].isin(KEEP_OWN)][COLS]
    df = df[(df["agglvl_code"] != 70) | (df["own_code"] == 0)]
    if df.empty:
        return None
    return df


def run(cfg: dict, http: Http) -> SourceResult:
    path = raw_dir("qcew_areas") / "qcew_areas.parquet"
    have = pd.read_parquet(path, columns=["year", "qtr"]).drop_duplicates() if path.exists() else pd.DataFrame(columns=["year", "qtr"])
    today = dt.date.today()
    end = (today.year, (today.month - 1) // 3 + 1)
    if have.empty:
        todo = list(quarters((START_YEAR, 1), end))
    else:
        last = max(zip(have["year"].astype(int), have["qtr"].astype(int), strict=True))
        all_q = list(quarters((START_YEAR, 1), end))
        i = all_q.index(last) if last in all_q else len(all_q) - 1
        todo = all_q[max(0, i - REVISE + 1):]
    frames, found = [], []
    for y, q in todo:
        df = fetch_quarter(http, y, q)
        if df is not None:
            frames.append(df)
            found.append(f"{y}Q{q}")
    if not frames and have.empty:
        raise SourceError("QCEW: no quarter found")
    fetched_at = utcnow().isoformat()
    total = len(have)
    if frames:
        new = pd.concat(frames, ignore_index=True).assign(fetched_at=fetched_at)
        total = len(upsert_parquet(new, path, KEYS))
    t = pd.read_csv(io.BytesIO(http.get(TITLES_URL, timeout=120).content), dtype=str)
    if not {"area_fips", "area_title"} <= set(t.columns) or len(t) < 3000:
        raise SourceError(f"QCEW area titles: unexpected file ({len(t)} rows, {list(t.columns)[:3]})")
    # the titles file lists some areas twice (same title); one row per area keeps the joins one-to-one
    t = t.drop_duplicates("area_fips", keep="first")
    write_parquet(t[["area_fips", "area_title"]].assign(fetched_at=fetched_at), raw_dir("qcew_titles") / "qcew_titles.parquet")
    q = pd.read_parquet(path, columns=["year", "qtr"]).astype(int)
    latest = max(zip(q["year"], q["qtr"], strict=True))
    last_day = dt.date(latest[0], 3 * latest[1] - 2, 1)
    return SourceResult(rows=total, detail={"quarters_read": found, "rows": total, "latest": f"{latest[0]}Q{latest[1]}"},
                        last_data_date=str(last_day))
