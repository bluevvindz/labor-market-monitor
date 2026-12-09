"""Federal Reserve Bank of Atlanta Wage Growth Tracker: median 12-month growth in hourly pay of the
same people a year apart (from the Current Population Survey), monthly since 1997.

Terms (atlantafed.org/en/terms-of-use): Bank-owned content may be reproduced when it is not for
commercial gain and is attributed to the Federal Reserve Bank of Atlanta. This site is non-commercial
and credits the Bank on every chart and download. Download: the workbook linked from
atlantafed.org/en/research-and-data/data/wage-growth-tracker.

We keep the 'data_overall' sheet (3-month moving averages: overall, job stayers, job switchers,
and other groups) and the 'Average Wage Quartile' sheet (12-month moving averages by wage quartile).
Each sheet has a note row, then a header row, then one row per month.
"""
from __future__ import annotations

import io

import pandas as pd

from lmm.core import Http, SourceError, SourceResult, raw_dir, utcnow, write_parquet

URL = ("https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/"
       "wage-growth-tracker/wage-growth-data.xlsx")
SHEETS = {"data_overall": "3mma", "Average Wage Quartile": "12mma"}
REQUIRED = {"data_overall": {"Overall", "Job Stayer", "Job Switcher"}}


def parse(raw: bytes) -> pd.DataFrame:
    try:
        book = pd.read_excel(io.BytesIO(raw), sheet_name=list(SHEETS), header=None)
    except Exception as e:  # noqa: BLE001 - any read failure means the file moved or changed
        raise SourceError(f"Atlanta Fed wage tracker: cannot read workbook ({e})") from e
    out = []
    for sheet, smoothing in SHEETS.items():
        d = book[sheet]
        # the header row is the first row whose second cell is text and whose first cell is empty
        hdr = next(i for i in range(min(10, len(d))) if pd.isna(d.iat[i, 0]) and isinstance(d.iat[i, 1], str))
        cols = [str(c).strip() for c in d.iloc[hdr].tolist()]
        body = d.iloc[hdr + 1:].copy()
        body.columns = ["month", *cols[1:]]
        body["month"] = pd.to_datetime(body["month"], errors="coerce")
        body = body.dropna(subset=["month"])
        missing = REQUIRED.get(sheet, set()) - set(body.columns)
        if missing:
            raise SourceError(f"Atlanta Fed wage tracker: sheet {sheet} lost columns {sorted(missing)}")
        long = body.melt(id_vars="month", var_name="series", value_name="value")
        long = long[long["series"].notna() & (long["series"] != "nan") & (long["series"] != "Recession")]
        long["value"] = pd.to_numeric(long["value"], errors="coerce")
        long = long.dropna(subset=["value"]).assign(smoothing=smoothing)
        out.append(long)
    df = pd.concat(out, ignore_index=True)
    df["month"] = df["month"].dt.date
    return df[["series", "smoothing", "month", "value"]].sort_values(["smoothing", "series", "month"]).reset_index(drop=True)


def run(cfg: dict, http: Http) -> SourceResult:
    df = parse(http.get(URL, timeout=300).content)
    if len(df) < 1000:
        raise SourceError(f"Atlanta Fed wage tracker: only {len(df)} values")
    write_parquet(df.assign(fetched_at=utcnow().isoformat()), raw_dir("wage_tracker") / "wage_tracker.parquet")
    return SourceResult(rows=len(df), detail={"rows": len(df), "last": str(df["month"].max())},
                        last_data_date=str(df["month"].max()))
