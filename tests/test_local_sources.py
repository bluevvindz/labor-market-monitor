"""LAUS and State and Metro CES bulk-file sources (added Dec 9 2026)."""
import pandas as pd
import pytest

from lmm.core import SourceError
from lmm.sources import bls_bulk, laus, sae
from lmm.testing import FixtureHttp


def test_listing_reads_file_timestamps():
    stamps = bls_bulk.listing(FixtureHttp(), "la")
    assert stamps["la.data.64.County"] == "12/2/2026 10:00 AM"


def test_changed_only_when_a_used_file_moves():
    old = {"a": "1/1/2026 10:00 AM", "b": "1/1/2026 10:00 AM"}
    assert not bls_bulk.changed(old, dict(old), ["a"])
    assert bls_bulk.changed({**old, "a": "2/1/2026 10:00 AM"}, old, ["a"])
    assert not bls_bulk.changed({**old, "b": "2/1/2026 10:00 AM"}, old, ["a"])
    assert bls_bulk.changed({}, old, ["a"]) and bls_bulk.changed(old, None, ["a"])


def test_read_data_drops_annual_averages_old_years_and_other_series():
    df = bls_bulk.read_data(FixtureHttp(), "la", "la.data.64.County", laus.keep_fn("CN", "U", ("03",)), 2010)
    assert df["series_id"].str.endswith("03").all()
    assert pd.to_datetime(df["month"]).min() >= pd.Timestamp("2010-01-01")
    # six fixture counties, Jan 2010 - Oct 2026 less Oct 2025, no M13 rows, plus Los Angeles County's early Nov 2026
    assert len(df) == 6 * (12 * 16 + 10 - 1) + 1


def test_laus_tidy_keys_and_preliminary():
    raw = pd.DataFrame({"series_id": ["LAUCN060850000000003", "LAUMT064194000000006", "LASST060000000000003"],
                        "month": [pd.Timestamp("2026-10-01").date()] * 3, "value": [4.0, 1e6, 5.0], "footnotes": ["P", "", ""]})
    c = laus.tidy("laus_county", raw.iloc[[0]], "t")
    assert (c.loc[0, "area_code"], c.loc[0, "measure"], c.loc[0, "seasonal"], bool(c.loc[0, "preliminary"])) == ("06085", "unemployment_rate", "U", True)
    assert laus.tidy("laus_metro", raw.iloc[[1]], "t").loc[0, "area_code"] == "41940"
    assert laus.tidy("laus_state", raw.iloc[[2]], "t").loc[0, "area_code"] == "06"


def test_sae_keeps_all_employees_at_supersector_level_only():
    ids = pd.Series(["SMS06000000000000001", "SMS06000000000000002", "SMU06419405051200001", "SMU06419409091000001"])
    assert sae.keep(ids).tolist() == [True, False, False, True]
    t = sae.tidy(pd.DataFrame({"series_id": ids[[3]].values, "month": [pd.Timestamp("2026-09-01").date()], "value": [10.0],
                               "footnotes": [""]}), "t")
    assert (t.loc[0, "state_fips"], t.loc[0, "area_code"], t.loc[0, "industry_code"], t.loc[0, "seasonal"]) == ("06", "41940", "90910000", "U")


def test_html_instead_of_data_is_an_error():
    class Blocked(FixtureHttp):
        def get(self, url, **kw):
            from lmm.testing import FakeResponse
            return FakeResponse("<!DOCTYPE html><html>Access Denied</html>")
    with pytest.raises(SourceError):
        bls_bulk.read_data(Blocked(), "la", "la.data.64.County", lambda s: s.notna(), 2000)
