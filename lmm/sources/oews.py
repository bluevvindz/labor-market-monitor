"""BLS Occupational Employment and Wage Statistics (OEWS): employment and wages by occupation,
nationally and for every metro area. Public domain.

Published once a year (the May reference period, released the following spring) as zipped Excel
files at bls.gov/oes/special-requests/oesm{YY}{nat,ma}.zip. Each run looks for the newest year
(this year minus 1, then minus 2) and keeps the national file for it and the year before, so the
site can show a one-year change, plus the metro file for the newest year. Only detailed
occupations are kept, plus the all-occupations total row. OEWS is not a time series: BLS warns against comparing years for some
occupations (survey and classification changes), so the site shows the change as a guide only.

Suppressed or capped cells ('*', '**', '#', '~') become null. '#' means the wage is above the top of
the published range ($239,200 a year in recent files), so high-wage jobs such as physicians have no
median here. Metro files also carry nonmetropolitan areas (AREA_TYPE 6); the marts keep metros only.
"""
from __future__ import annotations

import io
import zipfile

import pandas as pd

from lmm.core import Http, SourceError, SourceResult, raw_dir, utcnow, write_parquet

URL = "https://www.bls.gov/oes/special-requests/oesm{yy:02d}{kind}.zip"
KEEP = {"AREA": "area", "AREA_TITLE": "area_title", "AREA_TYPE": "area_type", "OCC_CODE": "occ_code",
        "OCC_TITLE": "occ_title", "O_GROUP": "o_group", "TOT_EMP": "tot_emp", "EMP_PRSE": "emp_prse",
        "JOBS_1000": "jobs_1000", "LOC_QUOTIENT": "loc_quotient", "H_MEDIAN": "h_median",
        "A_MEDIAN": "a_median", "A_MEAN": "a_mean"}
NUM = ["tot_emp", "emp_prse", "jobs_1000", "loc_quotient", "h_median", "a_median", "a_mean"]


def fetch(http: Http, year: int, kind: str) -> pd.DataFrame | None:
    """The detailed-occupation rows of one OEWS file, or None if BLS hasn't published that year."""
    r = http.get(URL.format(yy=year % 100, kind=kind), timeout=300, ok_statuses=(200, 404))
    if r.status_code == 404:
        return None
    try:
        z = zipfile.ZipFile(io.BytesIO(r.content))
    except zipfile.BadZipFile as e:
        raise SourceError(f"OEWS {year} {kind}: response is not a zip (blocked or moved?): {r.content[:120]!r}") from e
    with z:
        names = [n for n in z.namelist() if n.lower().endswith((".xlsx", ".csv")) and "field_descriptions" not in n.lower()]
        if not names:
            raise SourceError(f"OEWS {year} {kind}: no data file in zip ({z.namelist()[:5]})")
        name = max(names, key=lambda n: z.getinfo(n).file_size)
        raw = z.read(name)
    if name.lower().endswith(".csv"):
        df = pd.read_csv(io.BytesIO(raw), dtype=str)
    else:
        # the data sheet is the one with OCC_CODE (files can carry a notes or field-description sheet);
        # read only the columns we keep, which keeps the large metro file fast and small in memory
        sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None, nrows=0)
        sheet = next((s for s, h in sheets.items() if "OCC_CODE" in [str(c).strip().upper() for c in h.columns]), None)
        if sheet is None:
            raise SourceError(f"OEWS {year} {kind}: no sheet with OCC_CODE in {name}")
        df = pd.read_excel(io.BytesIO(raw), sheet_name=sheet, dtype=str,
                           usecols=lambda c: str(c).strip().upper() in KEEP)
    df.columns = [str(c).strip().upper() for c in df.columns]
    missing = [c for c in KEEP if c not in df.columns]
    if missing:
        raise SourceError(f"OEWS {year} {kind}: columns changed, missing {missing}")
    df = df[list(KEEP)].rename(columns=KEEP)
    # detailed occupations, plus the all-occupations total (00-0000): the metro AI ranking needs the
    # total to show how many of a metro's jobs have published detailed counts (audit 19); staging
    # splits them again so nothing sums the total with its parts
    df = df[df["o_group"].str.lower().isin(["detailed", "total"])].copy()
    for c in NUM:
        df[c] = pd.to_numeric(df[c].str.replace(",", "", regex=False), errors="coerce")
    df.insert(0, "year", year)
    return df


def run(cfg: dict, http: Http) -> SourceResult:
    from datetime import date
    this = date.today().year
    latest, nat = None, None
    for y in (this - 1, this - 2):
        nat = fetch(http, y, "nat")
        if nat is not None:
            latest = y
            break
    if latest is None:
        raise SourceError(f"OEWS: no national file for {this - 1} or {this - 2}")
    prev = fetch(http, latest - 1, "nat")
    metro = fetch(http, latest, "ma")
    if metro is None:
        raise SourceError(f"OEWS {latest}: national file published but no metro file")
    fetched_at = utcnow().isoformat()
    frames = {"oews_national": pd.concat([d for d in (nat, prev) if d is not None]), "oews_metro": metro}
    detail, rows = {"latest_year": latest}, 0
    for table, df in frames.items():
        df = df.assign(fetched_at=fetched_at).reset_index(drop=True)
        write_parquet(df, raw_dir(table) / f"{table}.parquet")
        detail[table] = len(df)
        rows += len(df)
    return SourceResult(rows=rows, detail=detail, last_data_date=f"{latest}-05-01")
