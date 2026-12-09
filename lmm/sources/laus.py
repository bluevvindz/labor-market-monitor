"""BLS Local Area Unemployment Statistics (LAUS): unemployment and labor force for every state,
metro area and county, monthly. Public domain.

From the bulk files at download.bls.gov/pub/time.series/la/ (see bls_bulk.py):
  la.data.3.AllStatesS   states, seasonally adjusted: rate, unemployed, employed, labor force,
                         employment-population ratio, participation rate
  la.data.60.Metro       metropolitan statistical areas, NOT seasonally adjusted
  la.data.64.County      counties, NOT seasonally adjusted
Metro and county estimates are only published unadjusted, so the site compares them with the
same month a year earlier (or a multi-year average of the same months), never month to month.

The files carry full history and are rewritten when BLS publishes (state release, then the
metro/county release about two weeks later; the annual benchmark in March revises five years),
so each table is replaced whole on every download rather than upserted. Kept from START_YEAR.
The most recent month is preliminary (footnote code P) and is revised the next month.
"""
from __future__ import annotations

import pandas as pd

from lmm.core import Http, SourceResult, State, raw_dir, utcnow, write_parquet
from lmm.sources import bls_bulk

START_YEAR = 2000
MEASURES = {"03": "unemployment_rate", "04": "unemployed", "05": "employed", "06": "labor_force",
            "07": "emp_pop_ratio", "08": "participation_rate"}
LOCAL_MEASURES = ("03", "04", "06")  # metros and counties: rate, unemployed, labor force
FILES = {
    # table: [(file, area-type prefix of the area code, seasonal code, measures kept), ...]
    # States also keep unadjusted labor force and unemployed: counties add up to those exactly,
    # which is how the county data is reconciled.
    "laus_state": [("la.data.3.AllStatesS", "ST", "S", tuple(MEASURES)), ("la.data.2.AllStatesU", "ST", "U", LOCAL_MEASURES)],
    "laus_metro": [("la.data.60.Metro", "MT", "U", LOCAL_MEASURES)],
    "laus_county": [("la.data.64.County", "CN", "U", LOCAL_MEASURES)],
}
COLUMNS = ["area_code", "measure", "seasonal", "month", "value", "preliminary", "fetched_at"]


def area_key(table: str, area_code: pd.Series) -> pd.Series:
    """Our join key: state FIPS (2), CBSA code (5) for metros, county FIPS (5)."""
    if table == "laus_state":
        return area_code.str[2:4]
    if table == "laus_metro":
        return area_code.str[4:9]
    return area_code.str[2:7]


def tidy(table: str, df: pd.DataFrame, fetched_at: str) -> pd.DataFrame:
    """Series rows -> one row per area, measure and month."""
    sid = df["series_id"]
    out = pd.DataFrame({
        "area_code": area_key(table, sid.str[3:18]).values,
        "measure": sid.str[18:20].map(MEASURES).values,
        "seasonal": sid.str[2].values,
        "month": df["month"].values,
        "value": df["value"].values,
        "preliminary": df["footnotes"].fillna("").str.contains("P").values,
        "fetched_at": fetched_at,
    })
    return out.sort_values(["area_code", "measure", "seasonal", "month"]).reset_index(drop=True)


def keep_fn(prefix: str, seasonal: str, measures: tuple[str, ...]):
    def keep(sid: pd.Series) -> pd.Series:
        return (sid.str.len() == 20) & (sid.str[2] == seasonal) & (sid.str[3:5] == prefix) & sid.str[18:20].isin(measures)
    return keep


def run(cfg: dict, http: Http) -> SourceResult:
    fetched_at = utcnow().isoformat()
    seen = State().source("laus").get("detail", {}).get("file_stamps")
    stamps = bls_bulk.listing(http, "la")
    detail: dict = {"file_stamps": stamps and {f[0]: stamps.get(f[0]) for files in FILES.values() for f in files}}
    rows, last = 0, None
    have_all = all((raw_dir(t) / f"{t}.parquet").exists() for t in FILES)
    for table, files in FILES.items():
        path = raw_dir(table) / f"{table}.parquet"
        if have_all and not bls_bulk.changed(stamps, seen, [f[0] for f in files]) and not getattr(http, "offline", False):
            detail[table] = {"skipped": "files unchanged since last download"}
            continue
        df = pd.concat([tidy(table, bls_bulk.read_data(http, "la", fname, keep_fn(prefix, seasonal, measures), START_YEAR), fetched_at)
                        for fname, prefix, seasonal, measures in files], ignore_index=True)
        write_parquet(df, path)
        detail[table] = {"rows": len(df), "areas": int(df["area_code"].nunique()), "last": str(df["month"].max())}
        rows += len(df)
        last = max(last or "", str(df["month"].max()))
    areas = bls_bulk.read_table(http, "la", "la.area")
    areas = areas[areas["area_type_code"].isin(["A", "B", "F"])]
    names = pd.DataFrame({"area_type": areas["area_type_code"].map({"A": "state", "B": "metro", "F": "county"}),
                          "area_code": [area_key({"A": "laus_state", "B": "laus_metro", "F": "laus_county"}[t], pd.Series([c])).iloc[0]
                                        for t, c in zip(areas["area_type_code"], areas["area_code"], strict=True)],
                          "area_name": areas["area_text"], "fetched_at": fetched_at})
    write_parquet(names.reset_index(drop=True), raw_dir("laus_areas") / "laus_areas.parquet")
    detail["laus_areas"] = {"rows": len(names)}
    return SourceResult(rows=rows, detail=detail, last_data_date=last)
