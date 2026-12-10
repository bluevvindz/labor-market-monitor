"""BLS "Alternative Measures of Labor Underutilization for States": U-1 to U-6 for every state and DC,
as 4-quarter moving averages, with the counts behind them. Public domain (BLS, LAUS program, from the CPS).

One workbook, www.bls.gov/lau/stalt-moave.xlsx, rewritten each quarter:
  - sheet "stalt-moave": 4-quarter averages from 2003 (window 2003 Q1-Q4) to the last window that
    does not touch October 2025;
  - sheet "11-month averages": the windows that include October 2025, for which the CPS collected no
    data (federal shutdown). BLS averages the other 11 months and says they are "not strictly
    comparable with averages for other time periods"; those rows carry excludes_oct_2025 = 1.
The workbook has no all-states total; the mart sums the states' counts (BLS's "Total, all states" row
in the release table, built the same way, is a golden figure). The CPS sample in a single state is small, which is why BLS publishes only 4-quarter averages.
www.bls.gov refuses requests without a contact User-Agent (LMM_USER_AGENT).

U-3 is the official unemployment rate definition. U-6 adds people who want a job but have stopped
looking ("marginally attached", including discouraged workers) and part-timers who want full-time work.
"""
from __future__ import annotations

import io

import pandas as pd

from lmm.core import Http, SourceError, SourceResult, raw_dir, utcnow, write_parquet

URL = "https://www.bls.gov/lau/stalt-moave.xlsx"
SHEETS = ["stalt-moave", "11-month averages"]   # the second may go once no window spans Oct 2025
OPTIONAL_SHEETS = {"11-month averages"}
RATES = {"U-1": "u1", "U-2": "u2", "U-3": "u3", "U-4": "u4", "U-5": "u5", "U-6": "u6"}
COUNTS = {"Unemployed 15+ weeks": "unemployed_15w", "Job losers": "job_losers",
          "Discouraged workers": "discouraged", "All marginally attached": "marginally_attached",
          "Involuntary part time employed": "part_time_economic", "Civilian labor force": "labor_force",
          "Employed": "employed", "Unemployed": "unemployed"}
TABLE = "stalt"


def parse_sheet(content: bytes, sheet: str) -> pd.DataFrame:
    try:
        d = pd.read_excel(io.BytesIO(content), sheet, header=None, dtype=str)
    except ValueError as e:
        if sheet in OPTIONAL_SHEETS:
            return pd.DataFrame()
        raise SourceError(f"stalt: sheet {sheet!r} missing ({e})") from e
    hdr = d.index[d.astype(str).apply(lambda c: c.str.strip()).eq("FIPS").any(axis=1)]
    if not len(hdr):
        raise SourceError(f"stalt {sheet}: no header row with FIPS")
    d.columns = [str(c).strip() for c in d.loc[hdr[0]]]
    d = d.loc[hdr[0] + 1:]
    need = ["FIPS", "State", "Start year", "Start quarter", "End year", "End quarter", "Unique period", *RATES, *COUNTS]
    missing = [c for c in need if c not in d.columns]
    if missing:
        raise SourceError(f"stalt {sheet}: columns changed, missing {missing}")
    d = d.dropna(subset=["FIPS", "End year"])
    d["FIPS"] = d["FIPS"].str.strip()
    d.loc[d["FIPS"].str.fullmatch(r"\d"), "FIPS"] = d["FIPS"].str.zfill(2)   # in case Excel drops a leading 0
    # states and DC carry 2-digit FIPS; BLS also lists Los Angeles County ('037') and New York City
    # ('51000'), left out
    d = d[d["FIPS"].str.fullmatch(r"\d{2}") & (d["FIPS"] != "00")].copy()
    out = pd.DataFrame({
        "fips": d["FIPS"].values, "area": d["State"].str.strip().values,
        "start_year": pd.to_numeric(d["Start year"]).astype(int).values,
        "start_qtr": pd.to_numeric(d["Start quarter"]).astype(int).values,
        "end_year": pd.to_numeric(d["End year"]).astype(int).values,
        "end_qtr": pd.to_numeric(d["End quarter"]).astype(int).values,
        "period_label": d["Unique period"].str.strip().values,
    })
    # the flag comes from the window itself (does it span 2025 Q4?), and must agree with BLS's sheet
    spans = ((out["start_year"] * 4 + out["start_qtr"]) <= 2025 * 4 + 4) & ((out["end_year"] * 4 + out["end_qtr"]) >= 2025 * 4 + 4)
    if sheet == "11-month averages" and not spans.all():
        raise SourceError(f"stalt: {int((~spans).sum())} rows on the 11-month sheet don't span October 2025")
    if sheet == "stalt-moave" and spans.any():
        raise SourceError(f"stalt: {int(spans.sum())} rows on the 4-quarter sheet span October 2025 (BLS reports no data for it)")
    out["excludes_oct_2025"] = spans.astype(int)
    # the window's last month: the date the window is filed under (and the anomaly check's period)
    out["month"] = pd.to_datetime(dict(year=out["end_year"], month=3 * out["end_qtr"], day=1)).dt.date
    for src, col in {**RATES, **COUNTS}.items():
        out[col] = pd.to_numeric(d[src].astype(str).str.replace(",", "").str.strip(), errors="coerce").values
    return out


def run(cfg: dict, http: Http) -> SourceResult:
    r = http.get(URL, timeout=120)
    if r.content[:2] != b"PK":
        raise SourceError(f"stalt: not an xlsx ({getattr(r, 'headers', {}).get('content-type')}, {len(r.content)} bytes)")
    df = pd.concat([parse_sheet(r.content, s) for s in SHEETS], ignore_index=True)
    # a window published on both sheets would be a BLS layout change: fail and look
    dup = df.duplicated(["fips", "end_year", "end_qtr"], keep=False)
    if dup.any():
        raise SourceError(f"stalt: {int(dup.sum())} windows appear on both sheets")
    states = df["fips"].nunique()
    if states != 51:
        raise SourceError(f"stalt: expected 50 states + DC, found {states}")
    if df[list(RATES.values())].isna().mean().max() > 0.01:
        raise SourceError("stalt: more than 1% of rates are empty")
    newest = df[(df["end_year"] * 4 + df["end_qtr"]) == (df["end_year"] * 4 + df["end_qtr"]).max()]
    if newest[list(RATES.values())].isna().any().any() or len(newest) != 51:
        raise SourceError(f"stalt: newest window incomplete ({len(newest)} areas, some rates empty?)")
    df["fetched_at"] = utcnow().isoformat()
    write_parquet(df, raw_dir(TABLE) / f"{TABLE}.parquet")
    last = df.sort_values(["end_year", "end_qtr"]).iloc[-1]
    end_month = f"{int(last['end_year'])}-{3 * int(last['end_qtr']):02d}-01"
    return SourceResult(rows=len(df), detail={"rows": len(df), "states": int(states),
                                              "latest": str(last["period_label"]),
                                              "last_modified": getattr(r, 'headers', {}).get("last-modified")},
                        last_data_date=end_month)
