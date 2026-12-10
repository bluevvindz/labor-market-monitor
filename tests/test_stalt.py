"""BLS state alternative measures workbook (added Dec 10 2026)."""
import pandas as pd
import pytest

from lmm.core import SourceError
from lmm.sources import stalt
from lmm.testing import FakeResponse, FixtureHttp
from lmm.testing_local import stalt_xlsx


def test_both_sheets_states_only_and_flags():
    x = stalt_xlsx()
    four = stalt.parse_sheet(x, "stalt-moave")
    eleven = stalt.parse_sheet(x, "11-month averages")
    assert four["fips"].nunique() == 51 and "037" not in set(four["fips"]) and "51000" not in set(four["fips"])
    assert (four["excludes_oct_2025"] == 0).all() and (eleven["excludes_oct_2025"] == 1).all()
    assert eleven[["end_year", "end_qtr"]].drop_duplicates().apply(tuple, axis=1).tolist() == [(2025, 4), (2026, 1), (2026, 2), (2026, 3)]
    assert str(eleven["month"].max()) == "2026-09-01"


def test_run_writes_all_windows(tmp_path, monkeypatch):
    monkeypatch.setenv("LMM_DATA_DIR", str(tmp_path))
    r = stalt.run({}, FixtureHttp())
    assert r.detail["states"] == 51 and r.last_data_date == "2026-09-01"


class _Html(FixtureHttp):
    def get(self, url, **kw):
        return FakeResponse(b"<html>blocked</html>")


def test_html_instead_of_xlsx_raises():
    with pytest.raises(SourceError, match="not an xlsx"):
        stalt.run({}, _Html())


def test_renamed_column_raises():
    import io
    x = pd.read_excel(io.BytesIO(stalt_xlsx()), "stalt-moave", header=None).replace("U-6", "U6")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        x.to_excel(xw, sheet_name="stalt-moave", header=False, index=False)
    with pytest.raises(SourceError, match="U-6"):
        stalt.parse_sheet(buf.getvalue(), "stalt-moave")


def test_flag_comes_from_the_window_and_must_match_the_sheet():
    import io
    x = stalt_xlsx()
    eleven = pd.read_excel(io.BytesIO(x), "11-month averages", header=None)
    four = pd.read_excel(io.BytesIO(x), "stalt-moave", header=None)
    # a 2026 annual window (2026 Q1-Q4) put on the 11-month sheet must be refused, not flagged
    bad = eleven.copy()
    bad.iloc[2, 3], bad.iloc[2, 4], bad.iloc[2, 5], bad.iloc[2, 6] = 2026, "01", 2026, "04"
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        four.to_excel(xw, sheet_name="stalt-moave", header=False, index=False)
        bad.to_excel(xw, sheet_name="11-month averages", header=False, index=False)
    with pytest.raises(SourceError, match="don't span October 2025"):
        stalt.parse_sheet(buf.getvalue(), "11-month averages")


def test_missing_11_month_sheet_is_allowed():
    import io
    four = pd.read_excel(io.BytesIO(stalt_xlsx()), "stalt-moave", header=None)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        four.to_excel(xw, sheet_name="stalt-moave", header=False, index=False)
    assert stalt.parse_sheet(buf.getvalue(), "11-month averages").empty
