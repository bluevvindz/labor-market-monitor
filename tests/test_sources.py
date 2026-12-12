import datetime as dt

import pandas as pd

from lmm.sources.bls import parse, period_start
from lmm.sources.indeed import weekly


def test_period_start_monthly_quarterly_and_annual():
    assert period_start(2026, "M03") == dt.date(2026, 3, 1)
    assert period_start(2026, "Q03") == dt.date(2026, 7, 1)
    assert period_start(2026, "M13") is None and period_start(2026, "Q05") is None


def test_parse_skips_missing_values_and_flags_empty_series():
    payload = {"status": "REQUEST_SUCCEEDED", "Results": {"series": [
        {"seriesID": "LNS14000000", "data": [
            {"year": "2025", "period": "M10", "value": "-", "footnotes": [{"text": "Data unavailable due to the 2025 lapse in appropriations."}]},
            {"year": "2025", "period": "M09", "value": "4.4", "footnotes": [{}]}]},
        {"seriesID": "JTS000000060000000JOR", "data": []}]}}
    df, missing = parse(payload, "2026-12-07T00:00:00+00:00")
    assert list(df["month"]) == [dt.date(2025, 9, 1)]
    assert missing == ["JTS000000060000000JOR"]


def test_weekly_keeps_last_day_of_each_iso_week():
    df = pd.DataFrame({"date": ["2026-11-02", "2026-11-05", "2026-11-08", "2026-11-09"], "g": "a", "v": [1, 2, 3, 4]})
    out = weekly(df, ["g"])
    assert list(out["date"]) == ["2026-11-08", "2026-11-09"]


def test_admin_support_series_matches_its_bls_title():
    """Audit 06 (Dec 2026): CES6056000001 is NAICS 56, the broad sector (9,058,700 jobs in Nov 2026),
    not 'Administrative and support services' (NAICS 561, CES6056100001, 8,529,000)."""
    import csv

    from lmm.core import SEEDS_DIR
    rows = {r["series_id"]: r for r in csv.DictReader(open(SEEDS_DIR / "bls_series.csv", encoding="utf-8"))}
    assert rows["CES6056000001"]["industry_code"] == "60560000"
    assert rows["CES6056000001"]["name"] == "Administrative and support and waste management and remediation services"
    assert "CES6056100001" not in rows or rows["CES6056100001"]["name"] == "Administrative and support services"
    gold = [r for r in csv.DictReader(open(SEEDS_DIR / "golden_figures.csv", encoding="utf-8"))
            if r["kind"] == "ces" and r["code"] == "60560000"]
    assert {r["month"]: float(r["value"]) for r in gold} == {"2026-11-01": 9058.7, "2025-11-01": 8973.9}
