"""Offline HTTP double serving tests/fixtures payloads, so CI runs the whole pipeline without network."""
from __future__ import annotations

import gzip
import json
import math

from lmm.core import REPO_ROOT, SourceError

FIX = REPO_ROOT / "tests" / "fixtures"


# Synthetic QCEW and BFS files in the publishers' layouts, made on the fly (small and deterministic).
QCEW_AREAS = [("US000", 10, 0, 150e6), ("US000", 11, 5, 128e6), ("US000", 11, 1, 2.9e6),
              ("06000", 50, 0, 18e6), ("06000", 51, 5, 15.5e6), ("11000", 50, 0, 0.8e6), ("11000", 51, 1, 0.19e6),
              ("48000", 50, 0, 13.5e6), ("C4194", 40, 0, 1.15e6), ("C4790", 40, 0, 3.2e6), ("C1242", 40, 0, 1.3e6),
              ("06085", 70, 0, 1.1e6), ("11001", 70, 0, 0.8e6), ("48453", 70, 0, 0.8e6), ("48301", 70, 0, 80),
              ("06999", 70, 0, 50), ("06085", 71, 5, 1.0e6)]
QCEW_HEAD = ("area_fips,own_code,industry_code,agglvl_code,size_code,year,qtr,disclosure_code,qtrly_estabs,month1_emplvl,"
             "month2_emplvl,month3_emplvl,total_qtrly_wages,taxable_qtrly_wages,qtrly_contributions,avg_wkly_wage,"
             "oty_month3_emplvl_pct_chg,oty_avg_wkly_wage_pct_chg")


def qcew_csv(y: int, q: int) -> str:
    t = (y - 2014) * 4 + q
    lines = [QCEW_HEAD]
    for fips, lvl, own, base in QCEW_AREAS:
        emp = round(base * (1 + 0.004 * t))
        wage = round(1000 * (1 + 0.009 * t))
        lines.append(f"{fips},{own},10,{lvl},0,{y},{q},,{round(emp / 20)},{emp},{emp},{emp},{emp * wage * 13},0,0,{wage},1.6,3.7")
    return "\n".join(lines) + "\n"


def qcew_titles() -> str:
    names = {"US000": "U.S. TOTAL", "06000": "California -- Statewide", "11000": "District of Columbia -- Statewide",
             "48000": "Texas -- Statewide", "C4194": "San Jose-Sunnyvale-Santa Clara, CA MSA",
             "C4790": "Washington-Arlington-Alexandria, DC-VA-MD-WV MSA", "C1242": "Austin-Round Rock-San Marcos, TX MSA",
             "06085": "Santa Clara County, California", "11001": "District of Columbia", "48453": "Travis County, Texas",
             "48301": "Loving County, Texas", "06999": "Unknown Or Undefined, California"}
    rows = [f'"{k}","{v}"' for k, v in names.items()] + [f'"9{i:04d}","Filler area {i}"' for i in range(3000)]
    return '"area_fips","area_title"\n' + "\n".join(rows) + "\n"


def bfs_csv() -> str:
    from lmm.core import read_csv_config
    geos = ["US", "NO", "MW", "SO", "WE"] + [r["abbr"] for r in read_csv_config("states.csv")]
    months = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
    lines = ["sa,naics_sector,series,geo,year," + ",".join(months)]
    share = {"BA_BA": 1.0, "BA_HBA": 0.32, "BA_WBA": 0.09, "BA_CBA": 0.06}
    for sa in ("A", "U"):
        for series, k in share.items():
            for g in geos:
                scale = 450000 if g == "US" else 9000
                for y in range(2016, 2027):
                    vals = []
                    for m in range(1, 13):
                        if (y, m) > (2026, 10):
                            vals.append("")
                        else:
                            t = (y - 2016) * 12 + m
                            vals.append(str(round(scale * k * (0.7 + 0.004 * t + 0.03 * math.sin(t / 4)))))
                    lines.append(f"{sa},TOTAL,{series},{g},{y}," + ",".join(vals))
            lines.append(f"{sa},NAICS11,BA_BA,US,2026," + ",".join(["100"] * 10 + ["", ""]))
    return "\n".join(lines) + "\n"


class FakeResponse:
    def __init__(self, body: bytes | str, status: int = 200):
        self.content = body if isinstance(body, bytes) else body.encode()
        self.text = self.content.decode("utf-8", "replace")
        self.status_code = status

    def json(self):
        return json.loads(self.text)


class FixtureHttp:
    offline = True

    def __init__(self):
        self.calls: list[str] = []

    def _route(self, url: str, body: dict | None = None) -> FakeResponse:
        if "api.bls.gov" in url:
            data = json.loads((FIX / "bls.json").read_text())
            wanted = set((body or {}).get("seriesid", []))
            data["Results"]["series"] = [s for s in data["Results"]["series"] if s["seriesID"] in wanted] + [
                {"seriesID": sid, "data": []} for sid in sorted(wanted - {s["seriesID"] for s in data["Results"]["series"]})]
            return FakeResponse(json.dumps(data))
        if "bls.gov/oes/special-requests/" in url:
            f = FIX / "oews" / url.rsplit("/", 1)[1]
            return FakeResponse(f.read_bytes()) if f.exists() else FakeResponse(b"not found", 404)
        if "oui.doleta.gov/unemploy/wkclaims/report.asp" in url:
            return FakeResponse(gzip.decompress((FIX / "claims" / "national.xml.gz").read_bytes()))
        if "oui.doleta.gov/unemploy/csv/ar539.csv" in url:
            return FakeResponse(gzip.decompress((FIX / "claims" / "ar539.csv.gz").read_bytes()))
        if "data.bls.gov/cew/data/api/" in url and "/industry/10" in url and not url.endswith("/industry/10.csv"):
            from lmm.testing_local import qcew_industry_csv
            y, q = (int(p) for p in url.split("/api/")[1].split("/")[:2])
            code = url.rsplit("/", 1)[1].removesuffix(".csv")
            return FakeResponse(qcew_industry_csv(y, q, code)) if (y, q) <= (2026, 2) else FakeResponse(b"", 404)
        if "data.bls.gov/cew/data/api/" in url:
            y, q = (int(p) for p in url.split("/api/")[1].split("/")[:2])
            return FakeResponse(qcew_csv(y, q)) if (y, q) <= (2026, 2) else FakeResponse(b"", 404)
        if "data.bls.gov/cew/doc/titles/area/area_titles.csv" in url:
            return FakeResponse(qcew_titles())
        if "census.gov/econ/bfs/csv/bfs_monthly.csv" in url:
            return FakeResponse(bfs_csv())
        if "atlantafed.org" in url and url.endswith(".xlsx"):
            return FakeResponse((FIX / "wage_tracker.xlsx").read_bytes())
        if url.endswith("bls.gov/lau/stalt-moave.xlsx"):
            from lmm.testing_local import stalt_xlsx
            return FakeResponse(stalt_xlsx())
        if "download.bls.gov/pub/time.series/" in url:
            from lmm.testing_local import route
            return FakeResponse(route(url))
        if "raw.githubusercontent.com/hiring-lab/" in url:
            return FakeResponse((FIX / "indeed" / url.rsplit("/", 1)[1]).read_bytes())
        raise SourceError(f"no fixture for {url}")

    def get(self, url: str, **kw) -> FakeResponse:
        self.calls.append(url)
        return self._route(url)

    def post(self, url: str, json: dict | None = None, **kw) -> FakeResponse:  # noqa: A002
        self.calls.append(url)
        return self._route(url, json)
