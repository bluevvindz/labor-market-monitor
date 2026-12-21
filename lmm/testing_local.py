"""Synthetic BLS bulk files (LAUS la.*, State and Metro CES sm.*) for offline runs and tests.

Shaped like the real files (tab-separated, padded series ids, M13 annual averages, a P footnote on
the newest month) with plausible values: every state, three metros and a handful of counties, from
2000 to October 2026, with the 2008-10 and April 2020 jumps so era-aware range tests see real shapes.
"""
from __future__ import annotations

import math

from lmm.core import read_csv_config

LAST = (2026, 10)
EARLY = (2026, 11)  # a month only the directly modelled counties have published yet
METROS = {"41940": ("06", "San Jose-Sunnyvale-Santa Clara, CA Metropolitan Statistical Area", 1.0e6),
          "47900": ("11", "Washington-Arlington-Alexandria, DC-VA-MD-WV Metropolitan Statistical Area", 3.4e6),
          "12420": ("48", "Austin-Round Rock-San Marcos, TX Metropolitan Statistical Area", 1.4e6)}
COUNTIES = {"06085": ("Santa Clara County, CA", 1.0e6), "06037": ("Los Angeles County, CA", 5.0e6),
            "11001": ("District of Columbia", 0.4e6), "48453": ("Travis County, TX", 0.8e6),
            "48301": ("Loving County, TX", 60.0), "48201": ("Harris County, TX", 2.4e6)}
SM_IND = {"00000000": 1.0, "05000000": 0.85, "30000000": 0.08, "50000000": 0.02, "90000000": 0.15, "90910000": 0.02}


def months(skip_shutdown: bool = False):
    for y in range(2000, LAST[0] + 1):
        for m in range(1, 13):
            if (y, m) <= LAST and not (skip_shutdown and (y, m) == (2025, 10)):
                yield y, m


def base_rate(y: int, m: int, seasonal: bool) -> float:
    t = y + (m - 1) / 12
    r = 4.6 + 0.6 * math.sin((t - 2000) / 1.7)
    if 2008.7 <= t < 2014:
        r += 4.5 * math.exp(-max(0.0, t - 2009.8) / 2.0)
    if 2020.25 <= t < 2021.5:
        r += 9.0 * math.exp(-(t - 2020.25) * 2.2)
    if not seasonal:
        r += 0.4 * math.cos(2 * math.pi * (m - 1) / 12)
    return max(2.0, r)


def listing(names: list[str]) -> str:
    rows = "".join(f'12/2/2026 10:00 AM {1000 + i:>12} <A HREF="/pub/time.series/x/{n}">{n}</A><br>'
                   for i, n in enumerate(names))
    return f"<html><head><title>download.bls.gov</title></head><body><pre>{rows}</pre></body></html>"


def _data(lines: list[str]) -> str:
    return "series_id                     \tyear\tperiod\t       value\tfootnote_codes\n" + "\n".join(lines) + "\n"


def _obs(sid: str, values: dict[tuple[int, int], float], d: int = 1) -> list[str]:
    out = []
    for (y, m), v in values.items():
        foot = "P" if (y, m) == LAST else ""
        out.append(f"{sid:<30}\t{y}\tM{m:02d}\t{v:>12.{d}f}\t{foot}")
    for y in sorted({y for y, _ in values}):
        vs = [v for (yy, _), v in values.items() if yy == y]
        if len(vs) == 12:
            out.append(f"{sid:<30}\t{y}\tM13\t{sum(vs) / 12:>12.{d}f}\t")
    return out


def _laus_values(seasonal: str, lf0: float, shift: float):
    # no LAUS estimate exists for October 2025 (household survey not collected in the shutdown)
    rate = {(y, m): round(base_rate(y, m, seasonal == "S") + shift, 1) for y, m in months(True)}
    lf = {(y, m): round(lf0 * (1 + 0.006 * (y - 2000) + 0.001 * m)) for y, m in months(True)}
    unemp = {k: round(lf[k] * rate[k] / 100) for k in rate}
    return rate, lf, unemp


def _laus(area_code: str, seasonal: str, lf0: float, shift: float, measures=("03", "04", "05", "06"),
          override=None) -> list[str]:
    rate, lf, unemp = override or _laus_values(seasonal, lf0, shift)
    vals = {"03": rate, "04": unemp, "05": {k: lf[k] - unemp[k] for k in lf}, "06": lf,
            "07": {k: 60.0 - rate[k] / 3 for k in rate}, "08": {k: 63.0 - (k[0] - 2000) * 0.1 for k in rate}}
    lines = []
    for code in measures:
        lines += _obs(f"LA{seasonal}{area_code}{code}", vals[code], 1 if code in ("03", "07", "08") else 0)
    return lines


def la_file(name: str) -> str:
    states = read_csv_config("states.csv")
    if name == "la.data.3.AllStatesS":
        lines = []
        for i, s in enumerate(states):
            lines += _laus(f"ST{s['fips']}00000000000", "S", 2.0e6 + 1e5 * i, (i % 7 - 3) * 0.3,
                           ("03", "04", "05", "06", "07", "08"))
        return _data(lines)
    if name == "la.data.2.AllStatesU":
        # states with fixture counties get their counties' sums, as in the real data
        cty = {}
        for i, (f, (_, lf0)) in enumerate(COUNTIES.items()):
            _, lf, un = _laus_values("U", lf0, 0.3 * (i - 2))
            agg = cty.setdefault(f[:2], [dict.fromkeys(lf, 0), dict.fromkeys(lf, 0)])
            for k in lf:
                agg[0][k] += lf[k]
                agg[1][k] += un[k]
        lines = []
        for i, s in enumerate(states):
            ov = None
            if s["fips"] in cty:
                lf, un = cty[s["fips"]]
                ov = ({k: round(100 * un[k] / lf[k], 1) for k in lf}, lf, un)
            lines += _laus(f"ST{s['fips']}00000000000", "U", 2.0e6 + 1e5 * i, (i % 7 - 3) * 0.3, ("03", "04", "06"), ov)
        return _data(lines)
    if name == "la.data.60.Metro":
        return _data(sum((_laus(f"MT{st}{cbsa}000000", "U", lf, -0.5) for cbsa, (st, _, lf) in METROS.items()), []))
    if name == "la.data.64.County":
        lines = sum((_laus(f"CN{f}00000000", "U", lf, 0.3 * (i - 2)) for i, (f, (_, lf)) in enumerate(COUNTIES.items())), [])
        # State-release day (Dec 18 2026): the county file already holds the next month for the counties BLS
        # models directly (Los Angeles County, Miami-Dade), two weeks before the rest of the counties.
        lines += [f"{'LAUCN0603700000000' + c:<30}\t{EARLY[0]}\tM{EARLY[1]:02d}\t{v:>12}\tP"
                  for c, v in (("03", "4.8"), ("04", "243506"), ("05", "4773234"), ("06", "5016740"))]
        return _data(lines)
    if name == "la.area":
        rows = ["area_type_code\tarea_code\tarea_text\tdisplay_level\tselectable\tsort_sequence"]
        rows += [f"A\tST{s['fips']}00000000000\t{s['name']}\t0\tT\t{i}" for i, s in enumerate(states)]
        rows += [f"B\tMT{st}{cbsa}000000\t{n}\t0\tT\t1" for cbsa, (st, n, _) in METROS.items()]
        rows += [f"F\tCN{f}00000000\t{n}\t0\tT\t2" for f, (n, _) in COUNTIES.items()]
        return "\n".join(rows) + "\n"
    raise KeyError(name)


def sm_file(name: str) -> str:
    states = read_csv_config("states.csv")
    if name == "sm.data.1.AllData":
        lines = []
        for i, s in enumerate(states):
            total = 1500 + 60 * i
            for ind, share in SM_IND.items():
                vals = {(y, m): total * share * (1 + 0.008 * (y - 2000)) * (0.86 if (y, m) == (2020, 4) else 1.0)
                        for y, m in months()}
                lines += _obs(f"SMS{s['fips']}00000{ind}01", vals)
                if s["fips"] in ("06", "11", "48"):
                    lines += _obs(f"SMU{s['fips']}00000{ind}01", {k: v * (1 + 0.01 * math.cos(k[1])) for k, v in vals.items()})
            lines += _obs(f"SMS{s['fips']}000000000000002", {k: 34.5 for k in months()})  # hours: dropped
        for cbsa, (st, _, lf) in METROS.items():
            for ind, share in SM_IND.items():
                vals = {(y, m): lf / 1000 * 0.9 * share * (1 + 0.01 * (y - 2000)) * (1 + 0.01 * math.cos(m)) for y, m in months()}
                lines += _obs(f"SMU{st}{cbsa}{ind}01", vals)
            lines += _obs(f"SMS{st}{cbsa}0000000001", {k: lf / 1000 * 0.9 * (1 + 0.01 * (k[0] - 2000)) for k in months()})
        return _data(lines)
    if name == "sm.area":
        return "area_code\tarea_name\n00000\tStatewide\n" + "".join(f"{c}\t{n.split(' Metropolitan')[0]}\n" for c, (_, n, _) in METROS.items())
    if name == "sm.state":
        return "state_code\tstate_name\n" + "".join(f"{s['fips']}\t{s['name']}\n" for s in states)
    raise KeyError(name)


def route(url: str) -> str | None:
    """Fixture body for a download.bls.gov/pub/time.series URL, or None if not ours."""
    if "download.bls.gov/pub/time.series/" not in url:
        return None
    survey, _, name = url.split("/pub/time.series/")[1].partition("/")
    if not name:
        return listing(["la.area", "la.data.2.AllStatesU", "la.data.3.AllStatesS", "la.data.60.Metro", "la.data.64.County"] if survey == "la"
                       else ["sm.area", "sm.state", "sm.data.1.AllData"])
    return la_file(name) if survey == "la" else sm_file(name)


# --- QCEW county by industry (lmm/sources/qcew_industry.py) -------------------------------------
# Private jobs by supersector for the fixture counties. Each state is the sum of its fixture counties
# (so the county-sum check holds exactly) and the U.S. is the sum of the states. DC's county cells are
# suppressed, as BLS publishes them, and so are most of Loving County's.
QI_SHARES = {"1011": 0.01, "1012": 0.06, "1013": 0.08, "1021": 0.18, "1022": 0.04, "1023": 0.06,
             "1024": 0.18, "1025": 0.17, "1026": 0.12, "1027": 0.04}
QI_COUNTIES = {"06085": 0.95e6, "06037": 3.9e6, "06999": 40, "11001": 0.5e6, "48453": 0.78e6, "48301": 60}
QI_HEAD = ("area_fips,own_code,industry_code,agglvl_code,size_code,year,qtr,disclosure_code,qtrly_estabs,"
           "month1_emplvl,month2_emplvl,month3_emplvl,total_qtrly_wages,avg_wkly_wage,lq_disclosure_code,lq_month3_emplvl")


def qcew_industry_csv(y: int, q: int, code: str) -> bytes:
    t = (y - 2014) * 4 + q
    tilt = {"06085": {"1022": 2.5, "1024": 1.4}, "48453": {"1012": 1.5}, "48301": {"1011": 40.0}}
    emp, rows = {}, []
    for fips, base in QI_COUNTIES.items():
        share = QI_SHARES[code] * tilt.get(fips, {}).get(code, 1.0)
        e = round(base * share * (1 + (0.006 if code in ("1025", "1012") else 0.002) * t))
        hidden = fips == "11001" or (fips == "48301" and code != "1011")
        emp[fips] = (e, hidden)
    by_state = {}
    for fips, (e, _) in emp.items():
        by_state[fips[:2]] = by_state.get(fips[:2], 0) + e
    us = sum(by_state.values())
    wage = round(1200 * (1 + 0.009 * t) * (1.8 if code == "1022" else 1.0))
    rows.append(("US000", 13, "", us, wage))
    rows += [(f"{s}000", 53, "", e, wage) for s, e in by_state.items()]
    rows += [(f, 73, "N" if h else "", 0 if h else e, 0 if h else wage) for f, (e, h) in emp.items()]
    out = [QI_HEAD]
    for f, lvl, disc, e, w in rows:
        out.append(f"{f},5,{code},{lvl},0,{y},{q},{disc},{max(1, round(e / 30))},{e},{e},{e},{e * w * 13},{w},{disc},"
                   f"{0 if disc else 1.0}")
        out.append(f"{f},3,{code},{lvl},0,{y},{q},,1,5,5,5,500,800,,1.0")   # local government rows are dropped
    return ("\n".join(out) + "\n").encode()


# --- BLS state alternative measures workbook (lmm/sources/stalt.py) -----------------------------
# Both sheets as BLS lays them out: a title row, a header row, then one row per state and window
# (4-quarter windows ending 2003 Q4 to 2025 Q3, then the 11-month windows that skip October 2025).
# Rates are computed from the counts, as BLS does, so the reconcile test holds. Los Angeles County and
# New York City rows are there to be dropped.
def stalt_xlsx() -> bytes:
    import io

    import pandas as pd
    cols = ["Record", "FIPS", "State", "Start year", "Start quarter", "End year", "End quarter", "Unique period",
            "Unemployed 15+ weeks", "Job losers", "Discouraged workers", "All marginally attached",
            "Involuntary part time employed", "Civilian labor force", "Employed", "Unemployed",
            "U-1", "U-2", "U-3", "U-4", "U-5", "U-6"]
    areas = [(s["fips"], s["name"]) for s in read_csv_config("states.csv")] + [("037", "Los Angeles County"),
                                                                               ("51000", "New York City")]
    windows = [(y, q) for y in range(2003, 2027) for q in range(1, 5) if (2003, 4) <= (y, q) <= (2026, 3)]

    def row(i, fips, name, y, q, eleven):
        lf = 2_000_000 + 37_000 * int(fips[-2:])
        r = base_rate(y, 3 * q, True) / 100
        une = round(lf * r, -2)
        marg, disc, pter = round(lf * 0.009, -2), round(lf * 0.002, -2), round(lf * r * 0.55, -2)
        lt, losers = round(une * 0.35, -2), round(une * 0.45, -2)
        sy, sq = (y, q + 1) if q < 4 else (y + 1, 1)
        sy -= 1
        pct = lambda n, d: round(100 * n / d, 1)  # noqa: E731
        label = f"{sy}:{sq} - {y}:{q}" + (" (excluding Oct.)" if eleven else "")
        return [i, fips, name, sy, f"{sq:02d}", y, f"{q:02d}", label, lt, losers, disc, marg, pter, lf, lf - une, une,
                pct(lt, lf), pct(losers, lf), pct(une, lf), pct(une + disc, lf + disc), pct(une + marg, lf + marg),
                pct(une + marg + pter, lf + marg)]

    sheets = {}
    for name, eleven in (("stalt-moave", False), ("11-month averages", True)):
        ws = [w for w in windows if (w >= (2025, 4)) == eleven]
        body = [row(i, f, n, y, q, eleven) for i, (f, n, (y, q)) in
                enumerate(((f, n, w) for f, n in areas for w in ws), 1)]
        top = [["State Alternative Measures of Labor Underutilization, 4-Quarter Moving-Average Series"] + [None] * (len(cols) - 1)]
        sheets[name] = pd.DataFrame(top + [cols] + body)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for name, d in sheets.items():
            d.to_excel(xw, sheet_name=name, header=False, index=False)
    return buf.getvalue()
