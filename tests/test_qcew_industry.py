"""QCEW county-by-industry source (added Dec 9 2026)."""
import pandas as pd
import pytest

from lmm.core import SourceError
from lmm.sources import qcew_industry
from lmm.testing import FakeResponse, FixtureHttp


def test_suppressed_cells_become_null_never_zero():
    df = qcew_industry.fetch(FixtureHttp(), 2026, 2, "1022")
    dc = df[df["area_fips"] == "11001"].iloc[0]
    assert dc["suppressed"] == 1 and pd.isna(dc["month3_emplvl"]) and pd.isna(dc["avg_wkly_wage"])
    shown = df[df["suppressed"] == 0]
    assert shown["month3_emplvl"].notna().all() and (shown["month3_emplvl"] > 0).all()


def test_keeps_private_us_state_county_only():
    df = qcew_industry.fetch(FixtureHttp(), 2026, 2, "1012")
    assert set(df["agglvl_code"]) == {13, 53, 73}
    assert "own_code" not in df.columns and (df["industry_code"] == "1012").all()


def test_future_quarter_is_none():
    assert qcew_industry.fetch(FixtureHttp(), 2026, 3, "1012") is None


class _Html(FixtureHttp):
    def get(self, url, **kw):
        return FakeResponse(b"<html>blocked</html>")


def test_html_instead_of_csv_raises():
    with pytest.raises(SourceError):
        qcew_industry.fetch(_Html(), 2026, 2, "1012")


class _Half(FixtureHttp):
    def get(self, url, **kw):
        if "2026/2/industry/1027" in url:
            return FakeResponse(b"", 404)
        return super().get(url, **kw)


def test_half_published_quarter_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("LMM_DATA_DIR", str(tmp_path))
    with pytest.raises(SourceError, match="2026Q2"):
        qcew_industry.run({}, _Half())
