"""BLS time series: payrolls (CES), JOLTS (national, by industry, by state), state unemployment (LAUS),
national CPS rates and nonfarm-business productivity.

API v2 with BLS_API_KEY: 50 series and 20 years per query, 500 queries a day. The series list and
each series' first year live in transform/seeds/bls_series.csv. The first run backfills; later runs
re-fetch the last six years and upsert, so the annual CES benchmark and JOLTS revisions (which reach back five
years) replace older values. The query count is the same either way: one query covers up to 20 years.
"""
from __future__ import annotations

import datetime as dt
import os

import pandas as pd

from lmm.core import Http, SourceError, SourceResult, raw_dir, read_csv_config, upsert_parquet, utcnow

URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
COLUMNS = ["series_id", "year", "period", "month", "value", "footnotes", "fetched_at"]
PER_QUERY, SPAN = 50, 20
REVISION_YEARS = 6  # CES benchmark and JOLTS annual revisions reach back 5 years


def period_start(year: int, period: str) -> dt.date | None:
    """First day of a monthly (M01-M12) or quarterly (Q01-Q04) period; annual averages are skipped."""
    if period.startswith("M") and period != "M13":
        return dt.date(year, int(period[1:]), 1)
    if period.startswith("Q") and period != "Q05":
        return dt.date(year, 3 * int(period[1:]) - 2, 1)
    return None


def parse(payload: dict, fetched_at: str) -> tuple[pd.DataFrame, list[str]]:
    if payload.get("status") != "REQUEST_SUCCEEDED":
        raise SourceError(f"BLS: {payload.get('status')} {payload.get('message')}")
    rows, missing = [], []
    for s in payload["Results"]["series"]:
        if not s.get("data"):
            missing.append(s["seriesID"])
        for d in s.get("data", []):
            month = period_start(int(d["year"]), d["period"])
            if month is None or d["value"] in ("-", "", "(NA)"):
                continue
            rows.append({"series_id": s["seriesID"], "year": int(d["year"]), "period": d["period"], "month": month,
                         "value": float(d["value"]),
                         "footnotes": "; ".join(f.get("text", "") for f in d.get("footnotes", []) if f and f.get("text")),
                         "fetched_at": fetched_at})
    return pd.DataFrame(rows, columns=COLUMNS), missing


def run(cfg: dict, http: Http) -> SourceResult:
    key = os.environ.get("BLS_API_KEY")
    if not key and not getattr(http, "offline", False):
        raise SourceError("BLS_API_KEY is not set")
    meta = read_csv_config("bls_series.csv")
    path = raw_dir("bls_series") / "bls_series.parquet"
    have = set(pd.read_parquet(path, columns=["series_id"])["series_id"].unique()) if path.exists() else set()
    this_year = dt.date.today().year
    fetched_at = utcnow().isoformat()
    # Group series by the first year to fetch: new series backfill from their start year, known ones refresh REVISION_YEARS.
    by_start: dict[int, list[str]] = {}
    for r in meta:
        first = this_year - REVISION_YEARS + 1 if r["series_id"] in have else int(r["start_year"] or cfg.get("start_year", 2000))
        by_start.setdefault(first, []).append(r["series_id"])
    frames, missing, queries = [], set(), 0
    for first, ids in sorted(by_start.items()):
        for i in range(0, len(ids), PER_QUERY):
            chunk = ids[i:i + PER_QUERY]
            y = first
            while y <= this_year:
                body = {"seriesid": chunk, "startyear": str(y), "endyear": str(min(this_year, y + SPAN - 1))}
                if key:
                    body["registrationkey"] = key
                df, miss = parse(http.post(URL, json=body).json(), fetched_at)
                queries += 1
                frames.append(df)
                missing |= set(miss)
                y += SPAN
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=COLUMNS)
    if df.empty:
        raise SourceError("BLS returned no observations")
    stored = upsert_parquet(df, path, keys=["series_id", "month"])
    # A series that returned nothing in this window AND has nothing stored is a broken id, not a delay.
    never = sorted(s for s in missing if s not in set(stored["series_id"]))
    return SourceResult(rows=len(df), detail={"queries": queries, "series_without_new_data": sorted(missing),
                                              "series_never_seen": never, "stored_rows": len(stored)},
                        last_data_date=str(df["month"].max()))
