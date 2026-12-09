"""Census Bureau Business Formation Statistics (BFS): applications for an employer ID (EIN) to start
a business, monthly, for the U.S. and each state. Public domain.

census.gov/econ/bfs/csv/bfs_monthly.csv, one row per series, place, sector and year with a column per
month. We keep the seasonally adjusted totals (all sectors) for:
  BA_BA  all business applications
  BA_HBA high-propensity applications (Census's model of which applications are likely to become
         employers: corporations, a planned first wage date, certain industries)
  BA_WBA applications that give a planned date for paying wages
  BA_CBA applications from corporations
An application is not a business and most never hire; the counts measure intent.
"""
from __future__ import annotations

import io

import pandas as pd

from lmm.core import Http, SourceError, SourceResult, raw_dir, utcnow, write_parquet

URL = "https://www.census.gov/econ/bfs/csv/bfs_monthly.csv"
SERIES = {"BA_BA", "BA_HBA", "BA_WBA", "BA_CBA"}
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def parse(raw: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(raw), dtype=str)
    need = {"sa", "naics_sector", "series", "geo", "year", *MONTHS}
    if not need <= set(df.columns):
        raise SourceError(f"BFS: columns changed, missing {sorted(need - set(df.columns))}")
    df = df[(df["sa"] == "A") & (df["naics_sector"] == "TOTAL") & df["series"].isin(SERIES)
            & (df["geo"].str.len() == 2) & ~df["geo"].isin(["NO", "MW", "SO", "WE"])]
    long = df.melt(id_vars=["series", "geo", "year"], value_vars=MONTHS, var_name="mon", value_name="value")
    long["value"] = pd.to_numeric(long["value"], errors="coerce")
    long = long.dropna(subset=["value"])
    long["month"] = pd.to_datetime(long["year"] + "-" + long["mon"], format="%Y-%b").dt.date
    return long[["series", "geo", "month", "value"]].sort_values(["series", "geo", "month"]).reset_index(drop=True)


def run(cfg: dict, http: Http) -> SourceResult:
    df = parse(http.get(URL, timeout=300).content)
    if df.empty or df["geo"].nunique() < 50:
        raise SourceError(f"BFS: {len(df)} rows, {df['geo'].nunique() if len(df) else 0} places")
    write_parquet(df.assign(fetched_at=utcnow().isoformat()), raw_dir("bfs") / "bfs.parquet")
    return SourceResult(rows=len(df), detail={"rows": len(df), "last": str(df["month"].max())},
                        last_data_date=str(df["month"].max()))
