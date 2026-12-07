"""Build the offline test fixtures.

tests/fixtures/bls.json: synthetic BLS API payload (deterministic values, real series ids and
periods) for a handful of series. tests/fixtures/indeed/*.csv: small slices of the real Indeed
Hiring Lab files (CC BY 4.0), cut from a local clone passed as the first argument.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pandas as pd

FIX = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
MONTHLY = {"CES0000000001": 150000, "CES0500000001": 128000, "CES0500000003": 30.0, "CES6054150001": 2200,
           "CES5051800001": 400, "CES6562000001": 21000, "CES9091000001": 2800,
           "JTS000000000000000JOR": 4.5, "JTS000000000000000HIR": 3.8, "JTS000000000000000QUR": 2.3,
           "JTS000000000000000LDR": 1.2, "JTS000000000000000JOL": 7000, "JTS000000000000000HIL": 5600,
           "JTS000000000000000LDL": 1800, "JTS510000000000000LDR": 1.3, "JTS510000000000000HIR": 3.1,
           "JTS000000060000000JOR": 4.4, "JTS000000060000000HIR": 3.6, "JTS000000060000000LDR": 1.1,
           "JTS000000480000000LDR": 1.0, "JTS000000160000000LDR": 1.1, "LASST060000000000003": 5.0, "LASST480000000000003": 4.0,
           "LNS14000000": 4.0, "LNS14027662": 2.2, "LNS14000012": 12.0, "LNS14000036": 7.0, "LNS14000089": 4.2, "LNS14000060": 3.6,
           "LNS11300000": 62.5, "LNS12300060": 80.0}
QUARTERLY = {"PRS85006093": 100.0, "PRS85006033": 100.0, "PRS85006043": 100.0}


def bls() -> dict:
    series = []
    for sid, base in MONTHLY.items():
        data = []
        for y in range(2016, 2027):
            for m in range(1, 13):
                if (y, m) > (2026, 10) or (sid.startswith("LNS") and (y, m) == (2025, 10)):
                    continue  # last month in the fixture; Oct 2025 CPS never published
                if sid.startswith("JTS000000") and sid[9:11] != "00" and (y, m) > (2025, 12):
                    continue  # state JOLTS end Dec 2025 in the API as of Dec 2026
                t = (y - 2016) * 12 + m
                v = base * (1 + 0.002 * t + 0.01 * math.sin(t / 5))
                if (y, m) in ((2020, 4), (2020, 5)) and sid.startswith("CES"):
                    v *= 0.86  # pandemic drop
                if sid == "JTS000000160000000LDR" and (y, m) == (2025, 12):
                    v = 10.9  # Idaho Dec 2025 as BLS published it: must be held, not published
                data.append({"year": str(y), "period": f"M{m:02d}", "periodName": "", "value": f"{v:.1f}",
                             "footnotes": [{}]})
        series.append({"seriesID": sid, "data": data[::-1]})
    for sid, base in QUARTERLY.items():
        data = []
        for y in range(1990, 2027):
            for q in range(1, 5):
                if (y, q) > (2026, 3):
                    continue
                t = (y - 2017) * 4 + q
                g = {"PRS85006093": 0.004, "PRS85006033": 0.002, "PRS85006043": 0.006}[sid]
                data.append({"year": str(y), "period": f"Q0{q}", "value": f"{base * (1 + g) ** t:.3f}", "footnotes": [{}]})
        series.append({"seriesID": sid, "data": data[::-1]})
    return {"status": "REQUEST_SUCCEEDED", "responseTime": 1, "message": [], "Results": {"series": series}}


def indeed(clone: Path) -> None:
    out = FIX / "indeed"
    out.mkdir(parents=True, exist_ok=True)
    agg = pd.read_csv(clone / "data/US/aggregate_job_postings_US.csv")
    agg[agg["date"] >= "2025-06-01"].to_csv(out / "aggregate_job_postings_US.csv", index=False)
    sec = pd.read_csv(clone / "data/US/job_postings_by_sector_US.csv")
    sec[(sec["date"] >= "2025-06-01") & sec["display_name"].isin(["Software Development", "Nursing", "Construction"])] \
        .to_csv(out / "job_postings_by_sector_US.csv", index=False)
    st = pd.read_csv(clone / "data/US/state_job_postings_us.csv")
    st[(st["date"] >= "2025-06-01") & st["state"].isin(["ca", "tx", "wa"])].to_csv(out / "state_job_postings_us.csv", index=False)
    me = pd.read_csv(clone / "data/US/metro_job_postings_us.csv")
    me[(me["date"] >= "2025-06-01") & me["cbsa_code"].isin([41860, 42660, 12420])].to_csv(out / "metro_job_postings_us.csv", index=False)
    ai = pd.read_csv(clone / "ai-tracker/AI_posting.csv")
    ai[(ai["date"] >= "2025-06-01") & ai["jobcountry"].isin(["US", "GB"])].to_csv(out / "AI_posting.csv", index=False)


def oews() -> None:
    """OEWS fixtures from the May 2021 national file that the GPTs-are-GPTs repo ships (public BLS
    data): the newest year (this year minus 1) and the year before, plus two made-up metros. Zipped
    CSVs; the real files are zipped Excel, and the parser reads either."""
    import io
    import zipfile
    from datetime import date

    import pandas as pd
    src = "https://raw.githubusercontent.com/openai/GPTs-are-GPTs/0471612fef3cc22b74fb884d27bff9dbd3770582/data/national_May2021_dl.csv"
    base = pd.read_csv(src, dtype=str)
    out = FIX / "oews"
    out.mkdir(parents=True, exist_ok=True)
    y = date.today().year - 1

    def num(s, k):
        v = pd.to_numeric(s.str.replace(",", "", regex=False), errors="coerce")
        return (v * k).round(0).astype("Int64").astype(str).replace("<NA>", "**")

    def write(df, name):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"{name[:-4]}/data.csv", df.to_csv(index=False))
        (out / name).write_bytes(buf.getvalue())

    for yy, k in ((y, 1.0), (y - 1, 0.99)):
        d = base.copy()
        d["TOT_EMP"] = num(d["TOT_EMP"], k)
        if yy == y:
            # the newest national file in the real layout: zipped Excel, a notes sheet before the data
            # sheet, and a field-descriptions file in the zip, so the Excel path is tested too
            xbuf = io.BytesIO()
            with pd.ExcelWriter(xbuf, engine="openpyxl") as xw:
                pd.DataFrame({"Notes": ["May estimates; see field descriptions"]}).to_excel(xw, sheet_name="Notes", index=False)
                d.to_excel(xw, sheet_name="national_dl", index=False)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr(f"oesm{yy % 100:02d}nat/national_M{yy}_dl.xlsx", xbuf.getvalue())
                z.writestr(f"oesm{yy % 100:02d}nat/field_descriptions.xlsx", xbuf.getvalue()[:0] or b"")
            (out / f"oesm{yy % 100:02d}nat.zip").write_bytes(buf.getvalue())
        else:
            write(d, f"oesm{yy % 100:02d}nat.zip")
    det = base[base["O_GROUP"] == "detailed"]
    metros = []
    for area, title, k in (("41860", "San Francisco-Oakland-Fremont, CA", 0.02), ("12420", "Austin-Round Rock-San Marcos, TX", 0.01)):
        d = det.copy()
        d["AREA"], d["AREA_TITLE"], d["AREA_TYPE"] = area, title, "4"
        d["TOT_EMP"] = num(d["TOT_EMP"], k)
        metros.append(d)
    write(pd.concat(metros), f"oesm{y % 100:02d}ma.zip")


if __name__ == "__main__":
    (FIX / "bls.json").write_text(json.dumps(bls()))
    oews()
    if len(sys.argv) > 1:
        indeed(Path(sys.argv[1]))
