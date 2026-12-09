import json

from lmm.cli import main


def test_offline_run_publishes(tmp_path, monkeypatch):
    monkeypatch.setenv("LMM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LMM_WAREHOUSE", str(tmp_path / "wh.duckdb"))
    assert main(["run", "--offline", "--force"]) == 0
    report = json.loads((tmp_path / "data" / "run_report.json").read_text())
    assert report["gate"] == "passed"
    pub = tmp_path / "data" / "public" / "v1"
    manifest = json.loads((pub / "manifest.json").read_text())
    assert {d["name"] for d in manifest["datasets"]} >= {"industry_jobs_monthly", "jolts_monthly", "state_monthly"}
    text = (pub / "jolts_monthly.json").read_text()
    assert "NaN" not in text and "Infinity" not in text
    # the fixture's Idaho Dec 2025 layoffs rate (10.9 after ~1.4, a series that rarely moves) is held
    holds = json.loads((pub / "anomaly_holds.json").read_text())["holds"]
    assert any(h["key"] == {"series_id": "JTS000000160000000LDR"} and h["period"] == "2025-12-01" for h in holds)


def test_waiting_source_does_not_block_publish(tmp_path, monkeypatch):
    """Dec 7-8 2026: with LMM_USER_AGENT unset, the empty OEWS marts failed min_rows and blocked
    every publish for 28 hours. A source waiting for its secret with no data must not block."""
    import lmm.cli as cli
    monkeypatch.setenv("LMM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LMM_WAREHOUSE", str(tmp_path / "wh.duckdb"))
    real = cli.ingest

    def ingest_without_oews(only, force, offline):
        res = real([n for n in cli.ORDER if n != "oews"], force, offline)
        res["oews"] = {"status": "waiting_for_secret", "secret": "LMM_USER_AGENT"}
        return res

    monkeypatch.setattr(cli, "ingest", ingest_without_oews)
    assert main(["run", "--offline", "--force"]) == 0
    report = json.loads((tmp_path / "data" / "run_report.json").read_text())
    assert report["gate"] == "passed"
    assert report["dbt"]["waiting_sources"] == ["oews"]


def test_waiting_without_data():
    from lmm.cli import waiting_without_data
    ing = {"oews": {"status": "waiting_for_secret"}, "bls": {"status": "ok"}}
    assert waiting_without_data(ing, {"oews_national": 0, "oews_metro": 0, "bls_series": 5}) == ("oews",)
    assert waiting_without_data(ing, {"oews_national": 10, "oews_metro": 0}) == ()
