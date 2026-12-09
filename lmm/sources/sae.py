"""BLS Current Employment Statistics, State and Metro Area (SAE): payroll jobs by industry for every
state and metropolitan area, monthly. Public domain.

From the bulk file download.bls.gov/pub/time.series/sm/sm.data.1.AllData (see bls_bulk.py), all
employees only (data type 01, thousands), at the supersector level plus federal, state and local
government. States publish seasonally adjusted supersectors; most metro industry series exist only
unadjusted, so both are kept and the marts prefer adjusted where BLS publishes it. Unadjusted
series are compared year over year only.

The file is rewritten at each state and metro release and at the annual benchmark (March, which
revises the prior years), so the table is replaced whole on each download. Kept from START_YEAR.
"""
from __future__ import annotations

import pandas as pd

from lmm.core import Http, SourceResult, State, raw_dir, utcnow, write_parquet
from lmm.sources import bls_bulk

START_YEAR = 2000
FILE = "sm.data.1.AllData"
# supersector + industry (8 digits) kept: totals, supersectors and the three levels of government
INDUSTRIES = {
    "00000000": "Total nonfarm", "05000000": "Total private", "06000000": "Goods producing",
    "07000000": "Service-providing", "08000000": "Private service-providing",
    "10000000": "Mining and logging", "15000000": "Mining, logging and construction", "20000000": "Construction",
    "30000000": "Manufacturing", "40000000": "Trade, transportation and utilities",
    "41000000": "Wholesale trade", "42000000": "Retail trade", "43000000": "Transportation and utilities",
    "50000000": "Information", "55000000": "Financial activities", "60000000": "Professional and business services",
    "65000000": "Education and health services", "70000000": "Leisure and hospitality", "80000000": "Other services",
    "90000000": "Government", "90910000": "Federal government", "90920000": "State government",
    "90930000": "Local government",
}
COLUMNS = ["state_fips", "area_code", "industry_code", "seasonal", "month", "value", "preliminary", "fetched_at"]


def keep(sid: pd.Series) -> pd.Series:
    return (sid.str.len() == 20) & (sid.str[18:20] == "01") & sid.str[10:18].isin(list(INDUSTRIES))


def tidy(df: pd.DataFrame, fetched_at: str) -> pd.DataFrame:
    sid = df["series_id"]
    out = pd.DataFrame({
        "state_fips": sid.str[3:5].values, "area_code": sid.str[5:10].values, "industry_code": sid.str[10:18].values,
        "seasonal": sid.str[2].values, "month": df["month"].values, "value": df["value"].values,
        "preliminary": df["footnotes"].fillna("").str.contains("P").values, "fetched_at": fetched_at})
    return out.sort_values(["state_fips", "area_code", "industry_code", "seasonal", "month"]).reset_index(drop=True)


def run(cfg: dict, http: Http) -> SourceResult:
    fetched_at = utcnow().isoformat()
    seen = State().source("sae").get("detail", {}).get("file_stamps")
    stamps = bls_bulk.listing(http, "sm")
    detail: dict = {"file_stamps": stamps and {FILE: stamps.get(FILE)}}
    path = raw_dir("sae") / "sae.parquet"
    if path.exists() and not bls_bulk.changed(stamps, seen, [FILE]) and not getattr(http, "offline", False):
        return SourceResult(rows=0, detail={**detail, "sae": {"skipped": "file unchanged since last download"}})
    df = tidy(bls_bulk.read_data(http, "sm", FILE, keep, START_YEAR), fetched_at)
    write_parquet(df, path)
    areas = bls_bulk.read_table(http, "sm", "sm.area")
    states = bls_bulk.read_table(http, "sm", "sm.state")
    names = pd.concat([pd.DataFrame({"kind": "area", "code": areas["area_code"], "name": areas["area_name"]}),
                       pd.DataFrame({"kind": "state", "code": states["state_code"], "name": states["state_name"]})],
                      ignore_index=True).assign(fetched_at=fetched_at)
    write_parquet(names, raw_dir("sae_areas") / "sae_areas.parquet")
    detail["sae"] = {"rows": len(df), "states": int(df["state_fips"].nunique()),
                     "areas": int(df[["state_fips", "area_code"]].drop_duplicates().shape[0]), "last": str(df["month"].max())}
    return SourceResult(rows=len(df), detail=detail, last_data_date=str(df["month"].max()))
