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
