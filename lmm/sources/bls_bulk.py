"""Shared reader for BLS bulk time-series files (download.bls.gov/pub/time.series/<survey>/).

The bulk files hold every series of a survey with full history, which is what local data needs:
thousands of county and metro series would cost hundreds of API queries a day. download.bls.gov
refuses requests without a contact User-Agent, so these sources require LMM_USER_AGENT.

Each data file is tab-separated: series_id, year, period, value, footnote_codes, with padded
fields. BLS rewrites the files when it publishes (about twice a month for LAUS and State and
Metro CES); the directory listing shows each file's timestamp, so a run downloads only when a file
it uses has changed (or when nothing is stored yet). Files are streamed to disk and filtered in
chunks, so a 550 MB file never sits in memory.
"""
from __future__ import annotations

import re
import tempfile
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from lmm.core import Http, SourceError

BASE = "https://download.bls.gov/pub/time.series/{survey}/"
LISTING = re.compile(r'(\d{1,2}/\d{1,2}/\d{4}\s+\d{1,2}:\d{2}\s*[AP]M)\s+\d+\s+<A HREF="[^"]+">([^<]+)</A>', re.I)
CHUNK = 500_000


def listing(http: Http, survey: str) -> dict[str, str]:
    """File name -> timestamp text from the survey's directory listing ({} if it can't be read)."""
    r = http.get(BASE.format(survey=survey), timeout=60)
    if "<html" in r.text[:500].lower() and "Access Denied" in r.text:
        raise SourceError(f"download.bls.gov refused the listing for {survey} (User-Agent?)")
    return {name.strip(): " ".join(stamp.split()) for stamp, name in LISTING.findall(r.text)}


def _download(http: Http, url: str, dest: Path) -> None:
    r = http.get(url, timeout=900)
    head = r.content[:200].lower()
    if b"<html" in head or b"<!doctype" in head:
        raise SourceError(f"{url}: got an HTML page instead of data (blocked or moved?)")
    dest.write_bytes(r.content)


def read_table(http: Http, survey: str, name: str) -> pd.DataFrame:
    """A small reference file (e.g. la.area, sm.industry) as strings with trimmed headers and cells."""
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / name
        _download(http, BASE.format(survey=survey) + name, p)
        df = pd.read_csv(p, sep="\t", dtype=str, keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]
    return df.apply(lambda s: s.str.strip())


def read_data(http: Http, survey: str, name: str, keep: Callable[[pd.Series], pd.Series],
              min_year: int) -> pd.DataFrame:
    """Rows of one data file whose series_id passes `keep`, monthly periods only (M13 annual
    averages dropped), from min_year. Columns: series_id, month (date), value, footnotes."""
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / name
        _download(http, BASE.format(survey=survey) + name, p)
        for chunk in pd.read_csv(p, sep="\t", dtype=str, keep_default_na=False, chunksize=CHUNK):
            chunk.columns = [c.strip() for c in chunk.columns]
            missing = {"series_id", "year", "period", "value"} - set(chunk.columns)
            if missing:
                raise SourceError(f"{survey}/{name}: columns changed, missing {sorted(missing)}")
            chunk["series_id"] = chunk["series_id"].str.strip()
            chunk["period"] = chunk["period"].str.strip()
            y = pd.to_numeric(chunk["year"], errors="coerce")
            sel = keep(chunk["series_id"]) & (y >= min_year) & chunk["period"].str.match(r"^M(0[1-9]|1[0-2])$")
            c = chunk[sel]
            if c.empty:
                continue
            month = pd.to_datetime(c["year"].str.strip() + "-" + c["period"].str[1:] + "-01").dt.date
            out.append(pd.DataFrame({
                "series_id": c["series_id"].values, "month": month.values,
                "value": pd.to_numeric(c["value"].str.strip(), errors="coerce").values,
                "footnotes": c.get("footnote_codes", pd.Series("", index=c.index)).str.strip().values}))
    if not out:
        raise SourceError(f"{survey}/{name}: no rows matched")
    df = pd.concat(out, ignore_index=True)
    return df.dropna(subset=["value"])


def changed(stamps: dict[str, str], seen: dict[str, str] | None, files: list[str]) -> bool:
    """True when any of `files` has a timestamp we haven't ingested (or the listing couldn't be read)."""
    if not stamps or not seen:
        return True
    return any(stamps.get(f) is None or stamps.get(f) != seen.get(f) for f in files)
