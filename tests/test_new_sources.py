"""Parsers for the sources added Dec 9 2026 (DOL claims, QCEW, Census BFS, Atlanta Fed) and the anomaly check."""
import gzip
import math

import pandas as pd
import pytest

from lmm import anomaly
from lmm.core import SourceError
from lmm.sources import bfs, claims, qcew, wage_tracker
from lmm.testing import FIX, FixtureHttp, bfs_csv


def test_claims_national_keeps_factor_only_weeks_and_parses_numbers():
    df = claims.parse_national(gzip.decompress((FIX / "claims" / "national.xml.gz").read_bytes()))
    real = df[df["ic_nsa"].notna()]
    assert real["ic_sa"].min() > 100000 and real["covered_emp"].notna().all()
    future = df[df["ic_nsa"].isna()]
    assert len(future) > 10 and future["ic_sf"].notna().all() and future["ic_sa"].isna().all()


def test_claims_national_rejects_html():
    with pytest.raises(SourceError):
        claims.parse_national(b"<!DOCTYPE html><html><body>blocked</body></html>")


def test_claims_states_map_eta539_columns():
    csv = b"st,rptdate,c1,c2,c3,c8,c18,c19\nCA,2026-01-03,1,2025-12-27,45034,381230,17951988,1.95\n"
    df = claims.parse_states(csv)
    r = df.iloc[0]
    assert (r["initial_claims"], r["continued_claims"], r["covered_emp"]) == (45034, 381230, 17951988)
    assert str(r["reflect_week"]) == "2025-12-27"
    with pytest.raises(SourceError):
        claims.parse_states(b"st,rptdate,c3\nCA,2026-01-03,1\n")


def test_qcew_keeps_areas_and_levels_we_use():
    http = FixtureHttp()
    df = qcew.fetch_quarter(http, 2026, 2)
    assert set(df["agglvl_code"]) == {10, 11, 50, 51, 40, 70}   # 71 (county by ownership) dropped
    assert qcew.fetch_quarter(http, 2026, 3) is None             # not published yet


def test_bfs_keeps_seasonally_adjusted_totals_for_us_and_states():
    df = bfs.parse(bfs_csv().encode())
    assert set(df["series"]) == {"BA_BA", "BA_HBA", "BA_WBA", "BA_CBA"}
    assert "US" in set(df["geo"]) and not {"NO", "MW", "SO", "WE"} & set(df["geo"])
    assert str(df["month"].max()) == "2026-10-01"


def test_wage_tracker_reads_header_row_and_both_sheets():
    df = wage_tracker.parse((FIX / "wage_tracker.xlsx").read_bytes())
    assert {"Overall", "Job Stayer", "Job Switcher"} <= set(df[df["smoothing"] == "3mma"]["series"])
    assert set(df["smoothing"]) == {"3mma", "12mma"}
    assert df["value"].between(-5, 15).all()


# --------------------------------------------------------------------------- anomaly check

def _series(values, start="2015-01-01"):
    return pd.DataFrame({"period": pd.date_range(start, periods=len(values), freq="MS"), "value": values})


def _prep(df, mode="log"):
    df = df.copy()
    df["x"] = df["value"].map(math.log) if mode == "log" else df["value"]
    return df


def test_anomaly_flags_a_spike_and_not_normal_moves():
    vals = [100 * (1 + 0.003 * i + 0.002 * math.sin(i)) for i in range(80)]
    g = _prep(_series(vals + [vals[-1] * 1.4]))
    assert anomaly.judge(g, len(g) - 1, 0.02, set()) is not None
    g2 = _prep(_series(vals + [vals[-1] * 1.004]))
    assert anomaly.judge(g2, len(g2) - 1, 0.02, set()) is None


def test_anomaly_ignores_pandemic_months_and_uses_pre_pandemic_scale():
    vals = [100 + 0.1 * i for i in range(62)] + [60]  # Apr 2020 collapse
    g = _prep(_series(vals, start="2015-02-01"))
    assert g["period"].iloc[-1] == pd.Timestamp("2020-04-01")
    assert anomaly.judge(g, len(g) - 1, 0.02, set()) is None


def test_scan_holds_spike_releases_when_confirmed(tmp_path, monkeypatch):
    monkeypatch.setenv("LMM_DATA_DIR", str(tmp_path / "data"))
    from lmm.core import raw_dir, write_parquet
    months = pd.date_range("2016-01-01", periods=110, freq="MS")
    base = [200000 + 500 * i + 300 * math.sin(i) for i in range(100)]

    def put(vals):
        df = pd.DataFrame({"series": "BA_BA", "geo": "US", "month": months[:len(vals)].date, "value": vals})
        write_parquet(df, raw_dir("bfs") / "bfs.parquet")

    put(base[:99] + [base[98] * 1.8])                 # a spike in the newest month
    r = anomaly.scan(state={"holds": []}, reviewed={})
    assert len(r["new"]) == 1 and r["new"][0]["key"] == {"series": "BA_BA", "geo": "US"}
    held = r["holds"]
    # it is left out of the load
    raw = pd.read_parquet(raw_dir("bfs") / "bfs.parquet")
    assert len(anomaly.drop_held("bfs", raw, held)) == len(raw) - 1
    # next month stays at the new level: confirmed, released
    put(base[:99] + [base[98] * 1.8, base[98] * 1.8 * 1.001])
    r2 = anomaly.scan(state={"holds": held}, reviewed={})
    assert r2["holds"] == [] and r2["released"][0]["released"].startswith("confirmed")
    # a spike that reverts stays held until a person accepts it
    put(base[:99] + [base[98] * 1.8, base[98]])
    r3 = anomaly.scan(state={"holds": held}, reviewed={})
    assert len(r3["holds"]) == 1
    r4 = anomaly.scan(state={"holds": held}, reviewed={held[0]["id"]: held[0]["value"]})
    assert r4["holds"] == [] and r4["released"][0]["released"] == "accepted by a reviewer"


def test_vectorized_rule_matches_judge():
    vals = [100 * (1 + 0.003 * i + 0.002 * math.sin(i)) for i in range(80)]
    g = _prep(_series(vals + [vals[-1] * 1.4, vals[-1]]))
    f = anomaly.flags_vectorized(g, 0.02)
    assert list(f.index[f["flag"]]) == [80]
    assert anomaly.judge(g, 80, 0.02, set()) is not None


def test_flat_rate_series_is_still_checked():
    # a rate published to 0.1 that almost never moves: median move 0, so the scale floors at 0.1
    vals = [1.4] * 70 + [1.5, 1.4] * 3 + [10.9]
    g = _prep(_series(vals, start="2010-01-01"), mode="diff")
    assert anomaly.judge(g, len(g) - 1, 0.3, set(), min_scale=0.1) is not None
    g2 = _prep(_series(vals[:-1] + [1.6], start="2010-01-01"), mode="diff")
    assert anomaly.judge(g2, len(g2) - 1, 0.3, set(), min_scale=0.1) is None


def _bfs(tmp_path, monkeypatch, vals):
    monkeypatch.setenv("LMM_DATA_DIR", str(tmp_path / "data"))
    from lmm.core import raw_dir, write_parquet
    months = pd.date_range("2016-01-01", periods=len(vals), freq="MS")
    df = pd.DataFrame({"series": "BA_BA", "geo": "US", "month": months.date, "value": vals})
    write_parquet(df, raw_dir("bfs") / "bfs.parquet")


def test_revised_old_hold_is_judged_again_and_reviewed_only_at_its_value(tmp_path, monkeypatch):
    base = [200000 + 500 * i + 300 * math.sin(i) for i in range(100)]
    _bfs(tmp_path, monkeypatch, base[:99] + [base[98] * 1.8])
    held = anomaly.scan(state={"holds": []}, reviewed={})["holds"]
    # six months later the publisher revises the old spike to another bad value: still judged
    later = base[:99] + [base[98] * 1.7] + [base[98] * (1 + 0.002 * i) for i in range(1, 7)]
    _bfs(tmp_path, monkeypatch, later)
    r = anomaly.scan(state={"holds": held}, reviewed={})
    assert r["released"][0]["released"].startswith("revised")
    assert len(r["holds"]) == 1 and r["holds"][0]["value"] == base[98] * 1.7
    # an accept at the old value doesn't cover a different value
    _bfs(tmp_path, monkeypatch, base[:99] + [base[98] * 1.7])
    r3 = anomaly.scan(state={"holds": []}, reviewed={held[0]["id"]: held[0]["value"]})
    assert len(r3["holds"]) == 1


def test_claims_combined_waits_for_complete_state_weeks():
    weeks = pd.date_range("2025-01-04", periods=40, freq="W-SAT")
    nat = pd.DataFrame({"week_ending": weeks.date, "ic_nsa": [200000.0] * 38 + [None, None],
                        "ic_sf": 100.0, "ic_sa": [200000.0] * 38 + [None, None],
                        "cc_nsa": [1.5e6] * 37 + [None] * 3, "cc_sf": 100.0, "cc_sa": [1.5e6] * 37 + [None] * 3})
    rows = []
    for w in weeks:
        n = 40 if w == weeks[-1] else 53   # the newest week: only 40 of 53 areas so far
        for k in range(53):
            rows.append({"state": f"S{k}", "week_ending": w.date(), "reflect_week": (w - pd.Timedelta(weeks=1)).date(),
                         "initial_claims": 200000 / 53 if k < n else None, "continued_claims": 1.5e6 / 53})
    out = anomaly.claims_combined(nat, pd.DataFrame(rows)).set_index("week_ending")
    assert out.loc[weeks[-2], "basis"] == "state_sum" and out.loc[weeks[-2], "ic_sa"] == 200000
    assert weeks[-1] not in out.index


def test_claims_holds_route_by_column_and_null_only_that_measure():
    weeks = pd.date_range("2025-01-04", periods=40, freq="W-SAT")
    nat = pd.DataFrame({"week_ending": weeks.date, "ic_nsa": [200000.0] * 39 + [None], "ic_sf": 100.0,
                        "ic_sa": [200000.0] * 39 + [None], "cc_nsa": [1.5e6] * 38 + [None] * 2, "cc_sf": 100.0,
                        "cc_sa": [1.5e6] * 38 + [None] * 2})
    rows = [{"state": f"S{k}", "week_ending": w.date(), "reflect_week": (w - pd.Timedelta(weeks=1)).date(),
             "initial_claims": 200000 / 53, "continued_claims": 1.5e6 / 53} for w in weeks for k in range(53)]
    st = pd.DataFrame(rows)
    out = anomaly.claims_combined(nat, st).set_index("week_ending")
    # week -2 is in DOL's file for new claims, but its continued claims come from the states
    assert out.loc[weeks[-2], "basis"] == "dol_national" and out.loc[weeks[-2], "basis_cc"] == "state_sum"
    hold = {"table": "claims_combined", "column": "cc_sa", "key": {}, "period": str(weeks[-2].date()), "basis": "state_sum"}
    after = anomaly.drop_held("claims_state", st, [hold])
    assert len(after) == len(st)
    assert after.loc[pd.to_datetime(after["reflect_week"]) == weeks[-2], "continued_claims"].isna().all()
    assert after["initial_claims"].notna().all()
    out2 = anomaly.claims_combined(nat, after).set_index("week_ending")
    assert pd.isna(out2.loc[weeks[-2], "cc_sa"]) and out2.loc[weeks[-1], "ic_sa"] == 200000
