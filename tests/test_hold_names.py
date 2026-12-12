"""Held values are listed with plain names (audit 04): what is held, where, and why."""
from lmm.anomaly import _lookups, describe, reason_text


def test_state_jolts_hold_is_named():
    lk = _lookups()
    h = {"table": "bls_series", "column": "value", "key": {"series_id": "JTS000000190000000LDR"},
         "period": "2025-09-01", "value": 2.1, "previous": 0.9, "ratio": 12.0}
    d = describe(h, lk)
    assert d["place"] == "Iowa" and d["fips"] == "19" and d["measure"] == "layoffs_rate"
    assert d["measure_label"] == "layoffs and discharges per 100 jobs"
    assert "0.9 to 2.1" in reason_text(h) and "12 times" in reason_text(h)


def test_unknown_codes_fall_back_to_the_code():
    lk = {"series": {}, "industry": {}, "state_fips": {}, "state_abbr": {}, "area": {}, "metro": {}}
    d = describe({"table": "indeed_metro", "column": "index_sa", "key": {"cbsa_code": "99999"}, "period": "2026-11-13"}, lk)
    assert d["place"] == "metro 99999"
    d = describe({"table": "bls_series", "column": "value", "key": {"series_id": "XYZ"}, "period": "2026-01-01"}, lk)
    assert "XYZ" in d["measure_label"]
    d = describe({"table": "something_new", "column": "v", "key": {"a": "1"}, "period": "2026-01-01"}, lk)
    assert d["series_key"] == "something_new|v|a=1"
