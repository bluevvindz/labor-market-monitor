"""BLS "Alternative Measures of Labor Underutilization for States": U-1 to U-6 for every state, DC and
the total of all states, as 4-quarter moving averages. Public domain (BLS, LAUS program, from the CPS).

One workbook, www.bls.gov/lau/stalt-moave.xlsx, rewritten each quarter:
  - sheet "stalt-moave": 4-quarter averages from 2003 (window 2003 Q1-Q4) to the last window that
    does not touch October 2025;
  - sheet "11-month averages": the windows that include October 2025, for which the CPS collected no
    data (federal shutdown). BLS averages the other 11 months and says they are "not strictly
    comparable with averages for other time periods"; those rows carry excludes_oct_2025 = 1.
The CPS sample in a single state is small, which is why BLS publishes only 4-quarter averages.
www.bls.gov refuses requests without a contact User-Agent (LMM_USER_AGENT).

U-3 is the official unemployment rate definition. U-6 adds people who want a job but have stopped
looking ("marginally attached", including discouraged workers) and part-timers who want full-time work.
"""
from __future__ import annotations

import io

import pandas as pd

from lmm.core import Http, SourceError, SourceResult, raw_dir, utcnow, write_parquet

URL = "https://www.bls.gov/lau/stalt-moave.xlsx"
SHEETS = {"stalt-moave": 0, "11-month averages": 1}   # sheet -> excludes_oct_2025
RATES = {"U-1": "u1", "U-2": "u2", "U-3": "u3", "U-4": "u4", "U-5": "u5", "U-6": "u6"}
COUNTS = {"Unemployed 15+ weeks": "unemployed_15w", "Job losers": "job_losers",
          "Discouraged workers": "discouraged", "All marginally attached": "marginally_attached",
          "Involuntary part time employed": "part_time_economic", "Civilian labor force": "labor_force",
          "Employed": "employed", "Unemployed": "unemployed"}
TABLE = "stalt"
TOTAL_NAMES = ("Total, all states", "United States", "U.S. total")


def parse_sheet(content: bytes, sheet: str) -> pd.DataFrame:
    try:
        d = pd.read_excel(io.BytesIO(content), sheet, header=None, dtype=str)
    except ValueError as e:
        raise SourceError(f"stalt: sheet {sheet!r} missing ({e})") from e
    hdr = d.index[d.astype(str).apply(lambda c: c.str.strip()).eq("FIPS").any(axis=1)]
    if not len(hdr):
        raise SourceError(f"stalt {sheet}: no header row with FIPS")
    d.columns = [str(c).strip() for c in d.loc[hdr[0]]]
    d = d.loc[hdr[0] + 1:]
    need = ["FIPS", "State", "End year", "End quarter", "Unique period", *RATES, *COUNTS]
    missing = [c for c in need if c not in d.columns]
    if missing:
        raise SourceError(f"stalt {sheet}: columns changed, missing {missing}")
    d = d.dropna(subset=["FIPS", "End year"])
    d["FIPS"] = d["FIPS"].str.strip()
    name = d["State"].str.strip()
    total = name.isin(TOTAL_NAMES)
    # states and DC carry 2-digit FIPS; BLS also lists a few big cities and counties (5 digits): left out
    keep = total | (d["FIPS"].str.fullmatch(r"\d{2}") & (d["FIPS"] != "00"))
    d = d[keep].copy()
    d.loc[name[keep].isin(TOTAL_NAMES).values, "FIPS"] = "US"
    out = pd.DataFrame({
        "fips": d["FIPS"].values, "area": name[keep].values,
        "end_year": pd.to_numeric(d["End year"]).astype(int).values,
        "end_qtr": pd.to_numeric(d["End quarter"]).astype(int).values,
        "period_label": d["Unique period"].str.strip().values,
        "excludes_oct_2025": SHEETS[sheet],
    })
    for src, col in {**RATES, **COUNTS}.items():
        out[col] = pd.to_numeric(d[src].astype(str).str.replace(",", "").str.strip(), errors="coerce").values
    return out


def run(cfg: dict, http: Http) -> SourceResult:
    r = http.get(URL, timeout=120)
    if r.content[:2] != b"PK":
        raise SourceError(f"stalt: not an xlsx ({r.headers.get('content-type')}, {len(r.content)} bytes)")
    df = pd.concat([parse_sheet(r.content, s) for s in SHEETS], ignore_index=True)
    # a window published on both sheets would be a BLS layout change: keep the 4-quarter one, but say so
    dup = df.duplicated(["fips", "end_year", "end_qtr"], keep=False)
    if dup.any():
        raise SourceError(f"stalt: {int(dup.sum())} windows appear on both sheets")
    states = df.loc[df["fips"] != "US", "fips"].nunique()
    if states < 51 or "US" not in set(df["fips"]):
        raise SourceError(f"stalt: expected 50 states + DC and the all-states total, found {states} states")
    if df[list(RATES.values())].isna().mean().max() > 0.01:
        raise SourceError("stalt: more than 1% of rates are empty")
    df["fetched_at"] = utcnow().isoformat()
    write_parquet(df, raw_dir(TABLE) / f"{TABLE}.parquet")
    last = df.loc[df["fips"] == "US"].sort_values(["end_year", "end_qtr"]).iloc[-1]
    end_month = f"{int(last['end_year'])}-{3 * int(last['end_qtr']):02d}-01"
    return SourceResult(rows=len(df), detail={"rows": len(df), "states": int(states),
                                              "latest": str(last["period_label"]),
                                              "last_modified": r.headers.get("last-modified")},
                        last_data_date=end_month)
