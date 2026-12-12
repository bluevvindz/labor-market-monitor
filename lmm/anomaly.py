"""Anomaly check: question any new value that moves far more than its own series normally does.

Runs after ingest and before the warehouse load. For every watched series it looks at the newest
CHECK_LAST observations and compares each one's move (from the previous value and from the median of the three before it,
whichever is smaller) with that series'
typical move (the median absolute move over the LOOKBACK observations before it, leaving out the
pandemic, when moves were abnormal: an era-aware scale). A move bigger than K times the typical one
and bigger than the series' floor is flagged.

A flagged value is HELD, not published: it is left out of the warehouse (so of every chart and
download), listed in the public anomaly_holds file and the Data page, and named in the pipeline alert.
The rest of the site keeps updating. A hold ends when:
  * the next observation confirms it (it keeps at least half the move, in the same direction, against
    the values before the jump): a real shift or a continuing trend, released automatically and noted;
  * the publisher revises the value (the new value is judged afresh);
  * a person reviews it and accepts it in transform/seeds/reviewed_anomalies.csv.
A one-off spike that reverts stays held until a person reviews it.

Holds persist in data/anomalies.json on the data branch, so they survive between runs.
"""
from __future__ import annotations

import csv
import json
import math
from collections.abc import Callable
from dataclasses import dataclass, field

import pandas as pd

from lmm.core import SEEDS_DIR, data_dir, log, table_root, utcnow

K = 8.0            # flag a move above K x the series' median absolute move (~5 standard deviations if normal)
CONFIRM = 0.5      # the next observation confirms the move if it keeps at least half of it, in the same direction
CHECK_LAST = 4     # only the newest observations are judged; older ones are history
LOOKBACK = 60
MIN_HISTORY = 24
PANDEMIC = (pd.Timestamp("2020-03-01"), pd.Timestamp("2021-06-30"))
LAUS_RATES = ("unemployment_rate", "participation_rate", "emp_pop_ratio")


@dataclass
class Spec:
    table: str
    key: list[str]               # columns naming one series
    period: str                  # date column
    value: str
    transform: Callable[[pd.DataFrame], pd.Series] | str = "log"   # 'log' (levels) or 'diff' (rates, % changes)
    floor: float = 0.02          # minimum move to flag, in transformed units
    where: Callable[[pd.DataFrame], pd.Series] | None = None
    k: float = K                 # noisier series get a higher multiple
    min_scale: float | None = None   # smallest typical move (default: the publication step, 0.1 for rates)
    extra: dict = field(default_factory=dict)


def _bls_units() -> dict[str, str]:
    with open(SEEDS_DIR / "bls_series.csv", encoding="utf-8", newline="") as f:
        return {r["series_id"]: r["unit"] for r in csv.DictReader(f)}


def _qcew_period(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["period"] = pd.to_datetime(df["year"].astype(int).astype(str) + "-" + (3 * df["qtr"].astype(int) - 2).astype(str) + "-01")
    return df


SPECS = [
    Spec("bls_series", ["series_id"], "month", "value", transform="bls"),
    # claims as published: DOL's national file, then the newest weeks summed from the state reports
    Spec("claims_combined", [], "week_ending", "ic_sa", floor=0.15),
    Spec("claims_combined", [], "week_ending", "cc_sa", floor=0.08),
    # state business applications are lumpy (bulk filings, year-end effects): backtest 2010-19 held
    # 3.5 per 1,000 at K=8, so they need a bigger move
    Spec("bfs", ["series", "geo"], "month", "value", floor=0.2, k=12.0),
    Spec("wage_tracker", ["series", "smoothing"], "month", "value", transform="diff", floor=0.6),
    Spec("indeed_postings", ["variable"], "date", "index_sa", floor=0.03),
    Spec("indeed_sector", ["variable", "sector"], "date", "index_sa", floor=0.05),
    Spec("indeed_state", ["state"], "date", "index_sa", floor=0.05),
    Spec("indeed_metro", ["cbsa_code"], "date", "index_sa", floor=0.08),
    Spec("indeed_ai", [], "date", "ai_share_pct", transform="diff", floor=0.5),
    Spec("qcew_areas", ["area_fips", "own_code"], "period", "oty_month3_emplvl_pct_chg", transform="diff", floor=2.0,
         where=lambda d: d["agglvl_code"].isin([10, 11, 50, 51, 40])),
    # Local data (LAUS, State and Metro CES). Metro and county series are unadjusted, so their usual
    # monthly move already includes seasonal swings; small counties are noisy, hence the high floors.
    Spec("laus_state", ["area_code", "measure", "seasonal"], "month", "value", transform="diff", floor=0.3,
         where=lambda d: d["measure"].isin(LAUS_RATES)),
    Spec("laus_state", ["area_code", "measure", "seasonal"], "month", "value", floor=0.02,
         where=lambda d: ~d["measure"].isin(LAUS_RATES)),
    Spec("laus_metro", ["area_code", "measure"], "month", "value", transform="diff", floor=1.0,
         where=lambda d: d["measure"] == "unemployment_rate"),
    Spec("laus_metro", ["area_code", "measure"], "month", "value", floor=0.03,
         where=lambda d: d["measure"] == "labor_force"),
    Spec("laus_county", ["area_code", "measure"], "month", "value", transform="diff", floor=1.5, k=10.0,
         where=lambda d: d["measure"] == "unemployment_rate"),
    # state U-6 and U-3, 4-quarter moving averages (CPS-based, small samples): quarterly windows, so a
    # usual move is a few tenths
    Spec("stalt", ["fips"], "month", "u6", transform="diff", floor=1.0),
    Spec("stalt", ["fips"], "month", "u3", transform="diff", floor=0.8),
    # state supersectors: backtest 2010-19 held 1.2 per 1,000 at K=8 (the 2010 census hiring), so K=10
    Spec("sae", ["state_fips", "area_code", "industry_code", "seasonal"], "month", "value", floor=0.03, k=10.0,
         where=lambda d: (d["area_code"] == "00000") & (d["seasonal"] == "S")),
    # metro industries are unadjusted: school-year swings in local government move 15-20% every July
    Spec("sae", ["state_fips", "area_code", "industry_code", "seasonal"], "month", "value", floor=0.2, k=10.0,
         where=lambda d: (d["area_code"] != "00000") & (d["seasonal"] == "U")),
]


def _read(table: str) -> pd.DataFrame:
    if table == "claims_combined":
        return claims_combined(_read("claims_national"), _read("claims_state"))
    files = sorted(table_root(table).glob("*.parquet"))
    frames = [pd.read_parquet(f) for f in files]
    frames = [f for f in frames if not f.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def complete_weeks(counts: pd.Series) -> pd.Series:
    """Weeks where every reporting area (50 states, DC, PR, VI) has a value: as many as the most seen
    in the last 26 weeks. The newest state file can be partial while states report during the week."""
    if counts.empty:
        return counts.astype(bool)
    counts = counts.sort_index()
    full = counts[counts.index >= counts.index.max() - pd.Timedelta(weeks=26)].max()
    return counts >= full


def claims_combined(nat: pd.DataFrame, st: pd.DataFrame) -> pd.DataFrame:
    """Claims as fct_claims_weekly publishes them: DOL's national seasonally adjusted figures, then the
    weeks the national file doesn't have yet as the complete state sum / DOL's seasonal factor, rounded
    to the thousand. `basis` says which. The same rule as the SQL, so the check sees what gets published."""
    if nat.empty:
        return pd.DataFrame()
    nat = nat.copy()
    nat["week_ending"] = pd.to_datetime(nat["week_ending"])
    nat = nat.sort_values("week_ending").set_index("week_ending")
    out = nat.loc[nat["ic_nsa"].notna(), ["ic_sa", "cc_sa"]].assign(basis="dol_national")
    # continued claims lag a week: where DOL's file has no continued claims yet, they come from the states
    out["basis_cc"] = nat["cc_nsa"].reindex(out.index).notna().map({True: "dol_national", False: "state_sum"})
    last = out.index.max()
    if not st.empty:
        st = st.copy()
        st["week_ending"] = pd.to_datetime(st["week_ending"])
        st["reflect_week"] = pd.to_datetime(st["reflect_week"])
        ic = st.groupby("week_ending")["initial_claims"].agg(["sum", "count"])
        ic = ic[complete_weeks(ic["count"])]["sum"]
        cc = st.dropna(subset=["reflect_week"]).groupby("reflect_week")["continued_claims"].agg(["sum", "count"])
        cc = cc[complete_weeks(cc["count"])]["sum"]
        new = ic[ic.index > last]
        if len(new):
            fill = pd.DataFrame(index=new.index)
            fill["ic_sa"] = (new / nat["ic_sf"].reindex(new.index) * 100 / 1000).round() * 1000
            ccn = cc.reindex(new.index)
            fill["cc_sa"] = (ccn / nat["cc_sf"].reindex(new.index) * 100 / 1000).round() * 1000
            fill["basis"] = "state_sum"
            fill["basis_cc"] = "state_sum"
            out = pd.concat([out, fill])
        # a continued-claims week missing from the national file is filled from the states as well
        gap = out.index[out["cc_sa"].isna() & (out.index > nat.index[nat["cc_nsa"].notna()].max())] \
            if nat["cc_nsa"].notna().any() else out.index[:0]
        for w in gap:
            if w in cc.index and pd.notna(nat["cc_sf"].get(w)) and nat["cc_sf"].get(w):
                out.loc[w, "cc_sa"] = round(cc[w] / nat["cc_sf"][w] * 100 / 1000) * 1000
    return out.reset_index().rename(columns={"index": "week_ending"})


def _series(spec: Spec, df: pd.DataFrame, units: dict[str, str]):
    """Yield (key dict, frame with period, value, x) per series, x being the transformed value."""
    if df.empty or spec.value not in df.columns:
        return
    if spec.table == "qcew_areas":
        df = _qcew_period(df)
    if spec.where is not None:
        df = df[spec.where(df)]
    df = df.dropna(subset=[spec.value]).copy()
    df["period"] = pd.to_datetime(df[spec.period])
    groups = df.groupby(spec.key, sort=False) if spec.key else [((), df)]
    for k, g in groups:
        k = k if isinstance(k, tuple) else (k,)
        key = dict(zip(spec.key, [str(v) for v in k], strict=True))
        bcol = "basis_cc" if spec.value == "cc_sa" else "basis"
        keep = ["period", spec.value] + ([bcol] if bcol in g.columns else [])
        g = g.sort_values("period")[keep].rename(columns={spec.value: "value", bcol: "basis"})
        mode, floor = spec.transform, spec.floor
        if mode == "bls":
            unit = units.get(key.get("series_id", ""), "")
            mode, floor = ("diff", 0.3) if unit == "percent" else ("log", 0.02)
        # rates are published to 0.1, so a series that usually doesn't move still has a typical move of
        # a tenth; levels get a tenth of a percent
        min_scale = spec.min_scale if spec.min_scale is not None else (0.1 if mode == "diff" else 0.001)
        if mode == "log":
            g = g[g["value"] > 0]
            g["x"] = g["value"].map(math.log)
        else:
            g["x"] = g["value"].astype(float)
        yield key, g.reset_index(drop=True), floor, min_scale


def _scale(moves: pd.Series, periods: pd.Series, min_scale: float) -> float | None:
    """Typical move: the median absolute move; where that is below the publication step (a rate that
    mostly doesn't change), the mean absolute move, but never below min_scale."""
    ok = moves[~periods.between(*PANDEMIC)].dropna().tail(LOOKBACK)
    if len(ok) < MIN_HISTORY:
        return None
    s = float(ok.abs().median())
    if s < min_scale:
        s = max(float(ok.abs().mean()), min_scale)
    return s


def hold_id(table: str, value_col: str, key: dict, period) -> str:
    return f"{table}|{value_col}|" + "|".join(f"{k}={v}" for k, v in sorted(key.items())) + f"|{pd.Timestamp(period).date()}"


def judge(g: pd.DataFrame, i: int, floor: float, held: set[int], k: float = K, min_scale: float = 0.001) -> dict | None:
    """Is observation i an outlier against the series before it (held observations left out)?"""
    prev = g.iloc[:i].drop(index=[j for j in held if j < i], errors="ignore")
    if len(prev) < MIN_HISTORY + 1:
        return None
    t = g.loc[i, "period"]
    if PANDEMIC[0] <= t <= PANDEMIC[1]:
        return None  # pandemic moves are judged only by the hard caps in the range tests
    moves = prev["x"].diff()
    scale = _scale(moves.iloc[1:], prev["period"].iloc[1:], min_scale)
    if scale is None:
        return None
    # The move must be big both from the previous value and from the median of the last three: one
    # accepted outlier then doesn't make the return to normal look like a second outlier, and the
    # second value at a new, confirmed level isn't flagged again.
    x = float(g.loc[i, "x"])
    a, b = x - float(prev["x"].iloc[-1]), x - float(prev["x"].iloc[-3:].median())
    move = a if abs(a) < abs(b) else b
    if abs(move) > k * scale and abs(move) > floor:
        return {"move": move, "scale": scale, "ratio": abs(move) / scale, "previous": float(prev["value"].iloc[-1]),
                "ref": x - move}
    return None


def confirmed(g: pd.DataFrame, i: int, ref: float, move: float) -> bool:
    """The next observation keeps at least CONFIRM of the move, in the same direction."""
    if i + 1 >= len(g):
        return False
    after = float(g.loc[i + 1, "x"]) - ref
    return after * move > 0 and abs(after) >= CONFIRM * abs(move)


def scan(state: dict | None = None, reviewed: dict | None = None) -> dict:
    """Update the hold list from the raw tables. Returns {'holds': [...], 'released': [...], 'new': [...]}."""
    state = state if state is not None else load_state()
    reviewed = reviewed if reviewed is not None else load_reviewed()
    units = _bls_units()
    old = {h["id"]: h for h in state.get("holds", [])}
    holds, released, new = [], [], []
    cache: dict[str, pd.DataFrame] = {}
    for spec in SPECS:
        if spec.table not in cache:
            cache[spec.table] = _read(spec.table)
        for key, g, floor, min_scale in _series(spec, cache[spec.table], units):
            if len(g) < MIN_HISTORY + 2:
                continue
            ids = [hold_id(spec.table, spec.value, key, p) for p in g["period"]]
            held_idx: set[int] = set()
            rejudge: set[int] = set()   # held values the publisher revised: judged again, however old
            # 1) carry forward existing holds on this series
            for i, hid in enumerate(ids):
                h = old.get(hid)
                if not h:
                    continue
                v = float(g.loc[i, "value"])
                if hid in reviewed and abs(reviewed[hid] - v) <= 1e-6 * max(1, abs(v)):
                    released.append(h | {"released": "accepted by a reviewer"})
                elif abs(v - h["value"]) > 1e-6 * max(1, abs(v)):
                    released.append(h | {"released": f"revised by the publisher to {v:g}; judged afresh"})
                    rejudge.add(i)
                elif "ref" in h and confirmed(g, i, h["ref"], h["move"]):
                    released.append(h | {"released": f"confirmed by the next value ({g.loc[i + 1, 'value']:g})"})
                else:
                    held_idx.add(i)
                    holds.append(h)
            # 2) judge the newest observations
            for i in sorted(set(range(max(0, len(g) - CHECK_LAST), len(g))) | rejudge):
                if i in held_idx:
                    continue
                v = float(g.loc[i, "value"])
                if ids[i] in reviewed and abs(reviewed[ids[i]] - v) <= 1e-6 * max(1, abs(v)):
                    continue  # accepted at this value; a later different value is judged again
                if ids[i] in old and any(r["id"] == ids[i] and not r["released"].startswith("revised") for r in released):
                    continue
                j = judge(g, i, floor, held_idx, spec.k, min_scale)
                if not j:
                    continue
                if confirmed(g, i, j["ref"], j["move"]):
                    continue  # the next value already kept the move: a real shift
                h = {"id": ids[i], "table": spec.table, "column": spec.value, "key": key,
                     "basis": str(g.loc[i, "basis"]) if "basis" in g.columns else None,
                     "period": str(g.loc[i, "period"].date()), "value": float(g.loc[i, "value"]),
                     "previous": j["previous"], "ratio": round(j["ratio"], 1), "scale": j["scale"],
                     "ref": j["ref"], "move": j["move"],
                     "first_flagged": utcnow().isoformat()}
                held_idx.add(i)
                holds.append(h)
                new.append(h)
    return {"holds": holds, "released": released, "new": new}


def flags_vectorized(g: pd.DataFrame, floor: float, k: float = K, min_scale: float = 0.001) -> pd.DataFrame:
    """The same rule as judge() and confirmed(), for every observation at once (no holds), for backtests."""
    x, per = g["x"], g["period"]
    d = x.diff()
    calm = d.where(~per.between(*PANDEMIC))
    roll = calm.abs().shift(1).rolling(LOOKBACK, min_periods=MIN_HISTORY)
    med, mean = roll.median(), roll.mean()
    scale = med.where(med >= min_scale, mean.clip(lower=min_scale))
    a = x - x.shift(1)
    b = x - x.shift(1).rolling(3).median()
    move = a.where(a.abs() < b.abs(), b)
    flag = (move.abs() > k * scale) & (move.abs() > floor) & ~per.between(*PANDEMIC)
    after = x.shift(-1) - (x - move)
    conf = (after * move > 0) & (after.abs() >= CONFIRM * move.abs())
    return g.assign(move=move, scale=scale, flag=flag & ~conf)


def backtest(start: str = "2010-01-01", end: str = "2019-12-31") -> pd.DataFrame:
    """How often would the rule have held a value? One row per table and column."""
    units, rows = _bls_units(), []
    cache: dict[str, pd.DataFrame] = {}
    for spec in SPECS:
        if spec.table not in cache:
            cache[spec.table] = _read(spec.table)
        n_obs = n_flag = n_series = 0
        examples = []
        for key, g, floor, min_scale in _series(spec, cache[spec.table], units):
            n_series += 1
            f = flags_vectorized(g, floor, spec.k, min_scale)
            f = f[f["period"].between(pd.Timestamp(start), pd.Timestamp(end))]
            n_obs += len(f)
            hit = f[f["flag"]]
            n_flag += len(hit)
            for _, r in hit.head(2).iterrows():
                if len(examples) < 6:
                    examples.append(f"{'/'.join(key.values())} {r['period'].date()} {r['value']:g} (x{abs(r['move']) / r['scale']:.0f})")
        rows.append({"table": spec.table, "column": spec.value, "series": n_series, "obs": n_obs, "held": n_flag,
                     "per_1000": round(1000 * n_flag / n_obs, 2) if n_obs else None, "examples": "; ".join(examples)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------- persistence

def state_path():
    return data_dir() / "anomalies.json"


def load_state() -> dict:
    p = state_path()
    if not p.exists():
        return {"holds": []}
    try:
        state = json.loads(p.read_text())
        if not isinstance(state, dict) or not isinstance(state.get("holds", []), list):
            raise ValueError("not a holds object")
        return state
    except (OSError, ValueError) as e:
        # a damaged file must not stop the load or export; the next scan rebuilds the holds from the data
        log.error("anomalies.json unreadable (%s); treating as no holds", e)
        return {"holds": [], "error": str(e)}


def save_state(result: dict) -> None:
    p = state_path()
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"updated_at": utcnow().isoformat(), "holds": result["holds"],
                               "released_this_run": result["released"]}, indent=1, default=str))
    tmp.replace(p)


def load_reviewed() -> dict[str, float]:
    """Reviewed and accepted values: id -> value accepted (a different value is judged again)."""
    p = SEEDS_DIR / "reviewed_anomalies.csv"
    if not p.exists():
        return {}
    with open(p, encoding="utf-8", newline="") as f:
        return {r["hold_id"]: float(r["value"]) for r in csv.DictReader(f) if r.get("decision") == "accept"}


def active_holds() -> dict[str, list[dict]]:
    """Current holds grouped by raw table, for the loader."""
    out: dict[str, list[dict]] = {}
    for h in load_state().get("holds", []):
        table = h["table"]
        if table == "claims_combined":
            # a week from DOL's national file is nulled there; a state-sum week is left out by dropping
            # that week's state reports, so the week isn't filled (as if it hadn't been reported yet)
            table = "claims_state" if h.get("basis") == "state_sum" else "claims_national"
        out.setdefault(table, []).append(h)
    return out


# which golden-figure kind (transform/seeds/golden_figures.csv) each watched table feeds
GOLDEN_KIND = {"bls_series": None, "claims_combined": "claims", "bfs": "bfs", "wage_tracker": "wgt", "qcew_areas": "qcew", "stalt": "stalt"}


HOLD_COLUMNS = ["hold_id", "source_table", "kind", "column_name", "period", "value", "series_key", "place", "fips",
                "measure", "measure_label", "previous", "ratio", "first_flagged", "publisher", "reason"]

PUBLISHER = {"bls_series": "BLS", "sae": "BLS", "laus_state": "BLS", "laus_metro": "BLS", "laus_county": "BLS",
             "qcew_areas": "BLS", "stalt": "BLS", "bfs": "Census Bureau", "claims_combined": "Labor Department",
             "wage_tracker": "Atlanta Fed", "indeed_postings": "Indeed Hiring Lab", "indeed_sector": "Indeed Hiring Lab",
             "indeed_state": "Indeed Hiring Lab", "indeed_metro": "Indeed Hiring Lab", "indeed_ai": "Indeed Hiring Lab"}


def _g(v) -> str:
    return f"{float(v):,.2f}".rstrip("0").rstrip(".") if v is not None else "n/a"


def reason_text(h: dict) -> str:
    """Why the value is held, in words. Automatic holds are not judged wrong: they await a check."""
    return f"Moved from {_g(h.get('previous'))} to {_g(h.get('value'))}, about {_g(h.get('ratio'))} times the series' usual move."

BLS_MEASURE = {"layoffs_rate": "layoffs and discharges per 100 jobs", "hires_rate": "hires per 100 jobs",
               "openings_rate": "job openings rate", "quits_rate": "quits per 100 jobs", "employees": "payroll jobs",
               "unemployment_rate": "unemployment rate"}
LAUS_MEASURE = {"unemployment_rate": "unemployment rate", "participation_rate": "labor force participation rate",
                "emp_pop_ratio": "employment-population ratio"}


def _lookups() -> dict:
    """Names for the codes a hold can carry. Any table missing (e.g. in a fixture) just gives no name."""
    out: dict = {"series": {}, "industry": {}, "state_fips": {}, "state_abbr": {}, "area": {}, "metro": {}}
    with open(SEEDS_DIR / "bls_series.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            out["series"][r["series_id"]] = r
            if r["program"] == "ces":
                out["industry"].setdefault(r["industry_code"], r["name"])
    with open(SEEDS_DIR / "states.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            out["state_fips"][r["fips"]] = r["name"]
            out["state_abbr"][r["abbr"]] = (r["fips"], r["name"])
    for table, code, name in (("sae_areas", "code", "name"), ("laus_areas", "area_code", "area_name")):
        df = _read(table)
        if not df.empty and code in df and name in df:
            out["area"].update({str(k): str(v) for k, v in zip(df[code], df[name], strict=True)})
    df = _read("indeed_metro")
    if not df.empty and "metro" in df:
        out["metro"].update({str(k): str(v) for k, v in zip(df["cbsa_code"], df["metro"], strict=True)})
    return out


def describe(h: dict, lk: dict) -> dict:
    """Plain place and measure names for one hold, so the public list says what is held, not just an id.
    Where a name can't be found, the raw code is shown rather than nothing."""
    t, key = h["table"], h.get("key") or {}
    place, fips, measure, label = None, None, h["column"], h["column"]
    if t == "bls_series":
        sid = key.get("series_id", "")
        r = lk["series"].get(sid)
        if r:
            measure = r["measure"]
            label = BLS_MEASURE.get(r["measure"], r["measure"].replace("_", " "))
            if r["program"].endswith("_state"):
                fips, place = r["industry_code"], r["name"]
            else:
                place = "United States"
                if r["program"] in ("ces", "jolts") and r["name"] not in ("Total nonfarm",):
                    label = f"{label}, {r['name']}"
        else:
            place, label = "United States", f"BLS series {sid}"
    elif t == "sae":
        sf, area = key.get("state_fips", ""), key.get("area_code", "")
        fips = sf
        place = lk["state_fips"].get(sf, sf) if area == "00000" else lk["area"].get(area, f"area {area}")
        label = f"payroll jobs in thousands, {lk['industry'].get(key.get('industry_code', ''), key.get('industry_code'))}"
        measure = "employees"
    elif t.startswith("laus_"):
        area = key.get("area_code", "")
        place = lk["area"].get(area) or lk["state_fips"].get(area[2:4] if t == "laus_state" else "", area)
        if t == "laus_county" and len(area) == 5:
            fips = area[:2]
        measure = key.get("measure", h["column"])
        label = LAUS_MEASURE.get(measure, measure.replace("_", " "))
    elif t == "bfs":
        geo = key.get("geo", "")
        fips, place = lk["state_abbr"].get(geo, (None, "United States" if geo == "US" else geo))
        label = "new business applications" if key.get("series") == "BA_BA" else f"business applications ({key.get('series')})"
        measure = "business_applications"
    elif t == "indeed_metro":
        place = lk["metro"].get(key.get("cbsa_code", ""), f"metro {key.get('cbsa_code')}")
        label, measure = "Indeed job postings index", "postings_index"
    elif t == "indeed_state":
        fips, place = lk["state_abbr"].get(key.get("state", ""), (None, key.get("state")))
        label, measure = "Indeed job postings index", "postings_index"
    elif t.startswith("indeed_"):
        place = "United States"
        label = "Indeed AI share of postings" if t == "indeed_ai" else "Indeed job postings index" + (
            f", {key['sector']}" if key.get("sector") else "")
    elif t == "claims_combined":
        place = "United States"
        label = "new jobless claims" if h["column"] == "ic_sa" else "continued jobless claims"
    elif t == "wage_tracker":
        place, label = "United States", f"wage growth, {key.get('series', '')}".rstrip(", ")
    elif t == "qcew_areas":
        area = key.get("area_fips", "")
        fips = area[:2] if len(area) == 5 else None
        place = lk["area"].get(area) or lk["state_fips"].get(area[:2], area)
        label = "jobs, change over a year (QCEW)"
    series_key = "|".join(f"{k}={v}" for k, v in sorted(key.items()))
    return {"place": place, "fips": fips, "measure": measure, "measure_label": label, "series_key": f"{t}|{h['column']}|{series_key}"}


def holds_table() -> pd.DataFrame:
    """Current holds as a warehouse table, so tests can tell a held value from a missing one and the
    public list of held values (fct_suppressed_values) can name each one."""
    rows = []
    holds = load_state().get("holds", [])
    lk = _lookups() if holds else {}
    for h in holds:
        kind = GOLDEN_KIND.get(h["table"])
        if h["table"] == "bls_series":
            sid = h["key"].get("series_id", "")
            kind = "ces" if sid.startswith("CE") else "jolts" if sid.startswith("JT") else "cps" if sid.startswith("LN") else "bls"
        elif h["table"] == "sae":  # golden kinds for State and Metro CES: statewide vs metro areas
            kind = "sae_state" if h["key"].get("area_code") == "00000" else "sae_metro"
        try:
            d = describe(h, lk)
        except Exception as e:  # noqa: BLE001 - a naming problem must not stop the load; the id still lists it
            log.error("could not name hold %s: %s", h.get("id"), e)
            d = {"place": None, "fips": None, "measure": h["column"], "measure_label": h["column"], "series_key": h["id"]}
        rows.append({"hold_id": h["id"], "source_table": h["table"], "kind": kind or h["table"],
                     "column_name": h["column"], "period": h["period"], "value": h["value"], **d,
                     "previous": h.get("previous"), "ratio": h.get("ratio"), "first_flagged": h.get("first_flagged"),
                     "publisher": PUBLISHER.get(h["table"], h["table"]), "reason": reason_text(h)})
    return pd.DataFrame(rows, columns=HOLD_COLUMNS)


QCEW_EMP_COLS = ["oty_month3_emplvl_pct_chg", "month1_emplvl", "month2_emplvl", "month3_emplvl"]

LONG_TABLES = {"bls_series", "bfs", "wage_tracker", "indeed_postings", "indeed_sector", "indeed_state",
               "indeed_metro", "indeed_ai", "laus_state", "laus_metro", "laus_county", "sae"}


def drop_held(table: str, df: pd.DataFrame, holds: list[dict]) -> pd.DataFrame:
    """Leave held values out of a raw table: the row goes in long tables (one value per row), the
    value becomes null in wide ones (claims_national, qcew_areas), as a missing release would look."""
    if not holds or df.empty:
        return df
    df = df.copy()
    if table == "claims_state":
        # null only the held measure for that week: the week then counts as incomplete and isn't filled,
        # while the other measure in the same rows (a different week) is untouched
        for h in holds:
            wcol, vcol = ("reflect_week", "continued_claims") if h["column"] == "cc_sa" else ("week_ending", "initial_claims")
            df.loc[pd.to_datetime(df[wcol]) == pd.Timestamp(h["period"]), vcol] = None
        return df
    per = _qcew_period(df)["period"] if table == "qcew_areas" else None
    for h in holds:
        col = h["column"]
        if col not in df.columns:
            continue
        pcol = per if per is not None else pd.to_datetime(df[("week_ending" if table == "claims_national" else "date" if table.startswith("indeed") else "month")])
        m = pcol == pd.Timestamp(h["period"])
        for k, v in h["key"].items():
            m &= df[k].astype(str) == v
        if m.any():
            if table in LONG_TABLES:
                df = df[~m]
                per = per[~m] if per is not None else None
            else:
                # a questioned QCEW job change takes that quarter's job levels with it, or the same jump
                # would still show through the levels
                cols = QCEW_EMP_COLS if table == "qcew_areas" and col == "oty_month3_emplvl_pct_chg" else [col]
                df.loc[m, cols] = None
    return df


def run() -> dict:
    try:
        result = scan()
    except Exception as e:  # noqa: BLE001 - the check must never stop the pipeline; it reports instead
        log.error("anomaly check failed: %s", e)
        return {"error": f"{type(e).__name__}: {e}"[:500], "holds": load_state().get("holds", []), "new": [], "released": []}
    save_state(result)
    for h in result["new"]:
        log.warning("anomaly HELD: %s %s %s = %g (previous %g, %.0fx its usual move)", h["table"], h["key"], h["period"],
                    h["value"], h["previous"], h["ratio"])
    for h in result["released"]:
        log.info("anomaly released: %s (%s)", h["id"], h["released"])
    return result


if __name__ == "__main__":
    import sys
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 200)
    if len(sys.argv) > 1 and sys.argv[1] == "backtest":
        print(backtest(*sys.argv[2:4]).to_string())
    else:
        print(json.dumps(scan(), indent=1, default=str)[:20000])
