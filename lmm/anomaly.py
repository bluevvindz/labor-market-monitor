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
  * the next observation confirms the new level (it stays within CONFIRM times the typical move of the
    held value): a real level shift, released automatically and noted;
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
CONFIRM = 3.0      # the next observation confirms a new level if it moves less than CONFIRM x the typical move
CHECK_LAST = 4     # only the newest observations are judged; older ones are history
LOOKBACK = 60
MIN_HISTORY = 24
PANDEMIC = (pd.Timestamp("2020-03-01"), pd.Timestamp("2021-06-30"))


@dataclass
class Spec:
    table: str
    key: list[str]               # columns naming one series
    period: str                  # date column
    value: str
    transform: Callable[[pd.DataFrame], pd.Series] | str = "log"   # 'log' (levels) or 'diff' (rates, % changes)
    floor: float = 0.02          # minimum move to flag, in transformed units
    where: Callable[[pd.DataFrame], pd.Series] | None = None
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
    Spec("claims_national", [], "week_ending", "ic_sa", floor=0.15),
    Spec("claims_national", [], "week_ending", "cc_sa", floor=0.08),
    Spec("bfs", ["series", "geo"], "month", "value", floor=0.15),
    Spec("wage_tracker", ["series", "smoothing"], "month", "value", transform="diff", floor=0.6),
    Spec("indeed_postings", ["variable"], "date", "index_sa", floor=0.03),
    Spec("indeed_sector", ["variable", "sector"], "date", "index_sa", floor=0.05),
    Spec("indeed_state", ["state"], "date", "index_sa", floor=0.05),
    Spec("indeed_metro", ["cbsa_code"], "date", "index_sa", floor=0.08),
    Spec("indeed_ai", [], "date", "ai_share_pct", transform="diff", floor=0.5),
    Spec("qcew_areas", ["area_fips", "own_code"], "period", "oty_month3_emplvl_pct_chg", transform="diff", floor=2.0,
         where=lambda d: d["agglvl_code"].isin([10, 11, 50, 51, 40])),
]


def _read(table: str) -> pd.DataFrame:
    files = sorted(table_root(table).glob("*.parquet"))
    frames = [pd.read_parquet(f) for f in files]
    frames = [f for f in frames if not f.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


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
        g = g.sort_values("period")[["period", spec.value]].rename(columns={spec.value: "value"})
        mode, floor = spec.transform, spec.floor
        if mode == "bls":
            unit = units.get(key.get("series_id", ""), "")
            mode, floor = ("diff", 0.3) if unit == "percent" else ("log", 0.02)
        if mode == "log":
            g = g[g["value"] > 0]
            g["x"] = g["value"].map(math.log)
        else:
            g["x"] = g["value"].astype(float)
        yield key, g.reset_index(drop=True), floor


def _scale(moves: pd.Series, periods: pd.Series) -> float | None:
    ok = moves[~periods.between(*PANDEMIC)].dropna().tail(LOOKBACK)
    if len(ok) < MIN_HISTORY:
        return None
    s = float(ok.abs().median())
    return s if s > 0 else None


def hold_id(table: str, value_col: str, key: dict, period) -> str:
    return f"{table}|{value_col}|" + "|".join(f"{k}={v}" for k, v in sorted(key.items())) + f"|{pd.Timestamp(period).date()}"


def judge(g: pd.DataFrame, i: int, floor: float, held: set[int]) -> dict | None:
    """Is observation i an outlier against the series before it (held observations left out)?"""
    prev = g.iloc[:i].drop(index=[j for j in held if j < i], errors="ignore")
    if len(prev) < MIN_HISTORY + 1:
        return None
    t = g.loc[i, "period"]
    if PANDEMIC[0] <= t <= PANDEMIC[1]:
        return None  # pandemic moves are judged only by the hard caps in the range tests
    moves = prev["x"].diff()
    scale = _scale(moves.iloc[1:], prev["period"].iloc[1:])
    if scale is None:
        return None
    # The move must be big both from the previous value and from the median of the last three: one
    # accepted outlier then doesn't make the return to normal look like a second outlier, and the
    # second value at a new, confirmed level isn't flagged again.
    x = float(g.loc[i, "x"])
    a, b = x - float(prev["x"].iloc[-1]), x - float(prev["x"].iloc[-3:].median())
    move = a if abs(a) < abs(b) else b
    if abs(move) > K * scale and abs(move) > floor:
        return {"move": move, "scale": scale, "ratio": abs(move) / scale, "previous": float(prev["value"].iloc[-1])}
    return None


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
        for key, g, floor in _series(spec, cache[spec.table], units):
            if len(g) < MIN_HISTORY + 2:
                continue
            ids = [hold_id(spec.table, spec.value, key, p) for p in g["period"]]
            held_idx: set[int] = set()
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
                elif i + 1 < len(g) and abs(g.loc[i + 1, "x"] - g.loc[i, "x"]) <= CONFIRM * h["scale"]:
                    released.append(h | {"released": f"confirmed by the next value ({g.loc[i + 1, 'value']:g})"})
                else:
                    held_idx.add(i)
                    holds.append(h)
            # 2) judge the newest observations
            for i in range(max(0, len(g) - CHECK_LAST), len(g)):
                if i in held_idx or ids[i] in reviewed:
                    continue
                if ids[i] in old and any(r["id"] == ids[i] and not r["released"].startswith("revised") for r in released):
                    continue
                j = judge(g, i, floor, held_idx)
                if not j:
                    continue
                if i + 1 < len(g) and abs(g.loc[i + 1, "x"] - g.loc[i, "x"]) <= CONFIRM * j["scale"]:
                    continue  # the move already held for another period: a real level shift
                h = {"id": ids[i], "table": spec.table, "column": spec.value, "key": key,
                     "period": str(g.loc[i, "period"].date()), "value": float(g.loc[i, "value"]),
                     "previous": j["previous"], "ratio": round(j["ratio"], 1), "scale": j["scale"],
                     "first_flagged": utcnow().isoformat()}
                held_idx.add(i)
                holds.append(h)
                new.append(h)
    return {"holds": holds, "released": released, "new": new}


def backtest(start: str = "2010-01-01", end: str = "2019-12-31") -> pd.DataFrame:
    """How often would the rule have fired in calm years? One row per table and column."""
    units, rows = _bls_units(), []
    cache: dict[str, pd.DataFrame] = {}
    for spec in SPECS:
        if spec.table not in cache:
            cache[spec.table] = _read(spec.table)
        n_obs = n_flag = n_series = 0
        examples = []
        for key, g, floor in _series(spec, cache[spec.table], units):
            n_series += 1
            for i in range(MIN_HISTORY + 1, len(g)):
                t = g.loc[i, "period"]
                if not (pd.Timestamp(start) <= t <= pd.Timestamp(end)):
                    continue
                n_obs += 1
                j = judge(g, i, floor, set())
                if j and not (i + 1 < len(g) and abs(g.loc[i + 1, "x"] - g.loc[i, "x"]) <= CONFIRM * j["scale"]):
                    n_flag += 1
                    if len(examples) < 5:
                        examples.append(f"{key} {t.date()} {g.loc[i, 'value']:g} (x{j['ratio']:.0f})")
        rows.append({"table": spec.table, "column": spec.value, "series": n_series, "obs": n_obs, "held": n_flag,
                     "per_1000": round(1000 * n_flag / n_obs, 2) if n_obs else None, "examples": "; ".join(examples)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------- persistence

def state_path():
    return data_dir() / "anomalies.json"


def load_state() -> dict:
    p = state_path()
    return json.loads(p.read_text()) if p.exists() else {"holds": []}


def save_state(result: dict) -> None:
    state_path().write_text(json.dumps({"updated_at": utcnow().isoformat(), "holds": result["holds"],
                                        "released_this_run": result["released"]}, indent=1, default=str))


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
        out.setdefault(h["table"], []).append(h)
    return out


def drop_held(table: str, df: pd.DataFrame, holds: list[dict]) -> pd.DataFrame:
    """Leave held values out of a raw table (the row's value becomes null)."""
    if not holds or df.empty:
        return df
    df = df.copy()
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
            df.loc[m, col] = None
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
