"""QCEW jobs and pay by industry for every county, private employers, quarterly. Public domain (BLS).

One file per industry and quarter from the open data API, data.bls.gov/cew/data/api/{y}/{q}/industry/{code}.csv.
We read the private-sector total (code 10) and the ten private supersectors, and keep the U.S. (agglvl 11/13),
states (51/53) and counties (71/73), private ownership (own_code 5) only.

Quarters kept: all of 2019 (the pre-pandemic normal the site compares against) and every quarter from
START_RECENT on. Each run re-reads the last REVISE quarters (BLS revises the previous quarters at each
release) and looks for the next one.

Suppressed cells: BLS hides a county's industry when publishing it would reveal one employer
(disclosure_code 'N'). The API prints those as zeros. Here employment and pay become null and
`suppressed` is true, so nothing downstream can read a hidden cell as zero jobs.
lq_month3_emplvl is BLS's own location quotient: the industry's share of the area's private jobs divided
by its share nationally (1.0 = same mix as the U.S.).
The API's over-the-year percentages are not kept: they are not adjusted when an employer moves its
reporting county or industry, so the marts compute changes from levels instead.
"""
from __future__ import annotations

import datetime as dt
import io

import pandas as pd

from lmm.core import Http, SourceError, SourceResult, raw_dir, upsert_parquet, utcnow

URL = "https://data.bls.gov/cew/data/api/{y}/{q}/industry/{code}.csv"
# private total, then the private supersectors (public administration, 1028, is government only;
# 1029 "unclassified" is a catch-all for unfiled establishments and is left out)
INDUSTRIES = {
    "10": "Total private",
    "1011": "Natural resources and mining",
    "1012": "Construction",
    "1013": "Manufacturing",
    "1021": "Trade, transportation, and utilities",
    "1022": "Information",
    "1023": "Financial activities",
    "1024": "Professional and business services",
    "1025": "Education and health services",
    "1026": "Leisure and hospitality",
    "1027": "Other services",
}
LEVELS = {11: "us", 13: "us", 51: "state", 53: "state", 71: "county", 73: "county"}
BASE_YEAR = 2019
START_RECENT = (2023, 1)
REVISE = 5
COLS = ["area_fips", "own_code", "industry_code", "agglvl_code", "year", "qtr", "disclosure_code",
        "qtrly_estabs", "month3_emplvl", "avg_wkly_wage"]
OPTIONAL = ["lq_month3_emplvl"]   # BLS's location quotient; not meaningful for the private total
KEYS = ["area_fips", "industry_code", "year", "qtr"]
TABLE = "qcew_industry"


def quarters(start: tuple[int, int], end: tuple[int, int]):
    y, q = start
    while (y, q) <= end:
        yield y, q
        y, q = (y + 1, 1) if q == 4 else (y, q + 1)


def fetch(http: Http, y: int, q: int, code: str) -> pd.DataFrame | None:
    r = http.get(URL.format(y=y, q=q, code=code), timeout=300, ok_statuses=(200, 404))
    if r.status_code == 404 or not r.content.strip():
        return None
    if r.content.lstrip()[:1] == b"<":
        raise SourceError(f"QCEW industry {code} {y}Q{q}: got HTML, not CSV")
    df = pd.read_csv(io.BytesIO(r.content), dtype={"area_fips": str, "industry_code": str, "disclosure_code": str},
                     low_memory=False)
    missing = [c for c in COLS if c not in df.columns]
    if missing:
        raise SourceError(f"QCEW industry {code} {y}Q{q}: columns changed, missing {missing}")
    for c in OPTIONAL:
        if c not in df.columns:
            if code != "10":
                raise SourceError(f"QCEW industry {code} {y}Q{q}: column {c} missing")
            df[c] = None
    extra = ["lq_disclosure_code"] if "lq_disclosure_code" in df.columns else []
    df = df[df["agglvl_code"].isin(LEVELS) & (df["own_code"] == 5)][COLS + OPTIONAL + extra].copy()
    if df.empty:
        return None
    df["industry_code"] = code
    hidden = df["disclosure_code"].fillna("").str.strip().eq("N")
    df["suppressed"] = hidden.astype(int)   # 1 = hidden by BLS
    df.loc[hidden, ["month3_emplvl", "avg_wkly_wage", "lq_month3_emplvl"]] = None
    if "lq_disclosure_code" in df.columns:   # BLS can hide the quotient on its own
        df.loc[df["lq_disclosure_code"].fillna("").astype(str).str.strip().eq("N"), "lq_month3_emplvl"] = None
    df = df.drop(columns=["lq_disclosure_code"], errors="ignore")
    return df.drop(columns=["own_code"])


def run(cfg: dict, http: Http) -> SourceResult:
    path = raw_dir(TABLE) / f"{TABLE}.parquet"
    have = (pd.read_parquet(path, columns=["year", "qtr"]).drop_duplicates().astype(int)
            if path.exists() else pd.DataFrame(columns=["year", "qtr"]))
    today = dt.date.today()
    end = (today.year, (today.month - 1) // 3 + 1)
    recent = list(quarters(START_RECENT, end))
    if have.empty:
        todo = [(BASE_YEAR, q) for q in range(1, 5)] + recent
    else:
        held = set(zip(have["year"], have["qtr"], strict=True))
        last = max(held)
        i = recent.index(last) if last in recent else len(recent) - 1
        window = set(recent[max(0, i - REVISE + 1):])
        # the revise window, any recent quarter missed earlier, and 2019 if it is not held yet
        todo = [(BASE_YEAR, q) for q in range(1, 5) if (BASE_YEAR, q) not in held] + \
            [yq for yq in recent if yq in window or yq not in held]
    frames, found = [], set()
    for y, q in todo:
        parts = []
        for code in INDUSTRIES:
            df = fetch(http, y, q, code)
            if df is None:
                break
            parts.append(df)
        # a quarter counts only when every industry file is out, so a half-published quarter never lands
        if len(parts) == len(INDUSTRIES):
            frames.extend(parts)
            found.add(f"{y}Q{q}")
        elif parts:
            raise SourceError(f"QCEW industry {y}Q{q}: only {len(parts)} of {len(INDUSTRIES)} industry files published")
    if not frames and have.empty:
        raise SourceError("QCEW industry: no quarter found")
    total = len(have)
    if frames:
        new = pd.concat(frames, ignore_index=True).assign(fetched_at=utcnow().isoformat())
        total = len(upsert_parquet(new, path, KEYS))
    q = pd.read_parquet(path, columns=["year", "qtr"]).astype(int)
    if (q["year"] == BASE_YEAR).sum() == 0:
        raise SourceError(f"QCEW industry: no {BASE_YEAR} quarter held; the comparisons with {BASE_YEAR} would be empty")
    latest = max(zip(q["year"], q["qtr"], strict=True))
    return SourceResult(rows=total, detail={"quarters_read": sorted(found), "rows": total, "latest": f"{latest[0]}Q{latest[1]}"},
                        last_data_date=str(dt.date(latest[0], 3 * latest[1] - 2, 1)))
