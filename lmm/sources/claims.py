"""U.S. Department of Labor weekly unemployment insurance claims. Public domain.

Two files from the DOL Office of Unemployment Insurance (oui.doleta.gov), both updated weekly:

* National (report r539cy, requested as XML through the form behind oui.doleta.gov/unemploy/claims.asp):
  initial claims and continued claims, not seasonally adjusted, DOL's seasonal factor and seasonally
  adjusted, the insured unemployment rate and covered employment, every week since 1967. The file also
  carries seasonal factors for future weeks with no values; those rows are dropped.
* States (ETA 539, oui.doleta.gov/unemploy/csv/ar539.csv): the raw weekly state reports, not
  seasonally adjusted. Data map (handbook 402, ETA 539): c2 = week the continued claims reflect,
  c3 = state UI initial claims (IC), c8 = state UI continued weeks claimed (CW), c18 = covered
  employment (CE). c19 is a 13-week rate used for extended-benefit triggers, not the weekly insured
  unemployment rate, so the marts compute that as CW / CE.

DOL revises recent weeks, so each run replaces the stored copy with the full current file.
"""
from __future__ import annotations

import datetime as dt
import io
import xml.etree.ElementTree as ET

import pandas as pd

from lmm.core import Http, SourceError, SourceResult, raw_dir, utcnow, write_parquet

NATIONAL_URL = "https://oui.doleta.gov/unemploy/wkclaims/report.asp"
STATE_URL = "https://oui.doleta.gov/unemploy/csv/ar539.csv"
STATE_START = "2000-01-01"
NAT_FIELDS = {"ic_nsa": "InitialClaims/NSA", "ic_sf": "InitialClaims/SF", "ic_sa": "InitialClaims/SA",
              "cc_nsa": "ContinuedClaims/NSA", "cc_sf": "ContinuedClaims/SF", "cc_sa": "ContinuedClaims/SA",
              "iur_nsa": "IUR/NSA", "iur_sa": "IUR/SA", "covered_emp": "CoveredEmployment"}


def _num(s: str | None) -> float | None:
    s = (s or "").replace(",", "").replace("\xa0", "").strip()
    try:
        return float(s) if s else None
    except ValueError:
        return None


def parse_national(xml: bytes) -> pd.DataFrame:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        raise SourceError(f"DOL national claims: not XML (blocked or moved?): {xml[:120]!r}") from e
    rows = []
    for w in root.iter("week"):
        r = {"week_ending": pd.to_datetime(w.findtext("weekEnded"), format="%m/%d/%Y").date()}
        r.update({k: _num(w.findtext(p)) for k, p in NAT_FIELDS.items()})
        rows.append(r)
    df = pd.DataFrame(rows, columns=["week_ending", *NAT_FIELDS])
    # Future weeks carry only DOL's seasonal factors. They are kept: the mart uses them to seasonally
    # adjust the newest weeks from the state reports when the national file lags.
    df = df[df["ic_nsa"].notna() | df["ic_sf"].notna()].reset_index(drop=True)
    if df["ic_nsa"].notna().sum() < 1000:
        raise SourceError(f"DOL national claims: only {len(df)} weeks parsed")
    return df


def parse_states(csv: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(csv), dtype={"st": str}, low_memory=False)
    need = {"st", "rptdate", "c2", "c3", "c8", "c18"}
    if not need <= set(df.columns):
        raise SourceError(f"ETA 539: columns changed, missing {sorted(need - set(df.columns))}")
    df = df[["st", "rptdate", "c2", "c3", "c8", "c18"]].rename(columns={
        "st": "state", "rptdate": "week_ending", "c2": "reflect_week", "c3": "initial_claims",
        "c8": "continued_claims", "c18": "covered_emp"})
    df["week_ending"] = pd.to_datetime(df["week_ending"], errors="coerce")
    df["reflect_week"] = pd.to_datetime(df["reflect_week"], errors="coerce")
    df = df[df["week_ending"] >= STATE_START].dropna(subset=["week_ending"])
    for c in ("initial_claims", "continued_claims", "covered_emp"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["week_ending"] = df["week_ending"].dt.date
    df["reflect_week"] = df["reflect_week"].dt.date
    return df.drop_duplicates(["state", "week_ending"], keep="last").sort_values(["state", "week_ending"]).reset_index(drop=True)


def run(cfg: dict, http: Http) -> SourceResult:
    fetched_at = utcnow().isoformat()
    this = dt.date.today().year
    r = http.post(NATIONAL_URL, data={"level": "us", "final_yr": str(this + 1), "strtdate": "1967",
                                      "enddate": str(this), "filetype": "xml", "submit": "Submit"}, timeout=300)
    nat = parse_national(r.content)
    st = parse_states(http.get(STATE_URL, timeout=300).content)
    if st["state"].nunique() < 50:
        raise SourceError(f"ETA 539: only {st['state'].nunique()} states")
    for table, df in {"claims_national": nat, "claims_state": st}.items():
        write_parquet(df.assign(fetched_at=fetched_at), raw_dir(table) / f"{table}.parquet")
    detail = {"claims_national": {"rows": len(nat), "last": str(nat.loc[nat["ic_nsa"].notna(), "week_ending"].max())},
              "claims_state": {"rows": len(st), "last": str(st["week_ending"].max())}}
    last = max(detail["claims_national"]["last"], detail["claims_state"]["last"])
    return SourceResult(rows=len(nat) + len(st), detail=detail, last_data_date=last)
