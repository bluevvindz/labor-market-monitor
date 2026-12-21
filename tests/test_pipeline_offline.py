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
    # audit 30: notice beside files built from non-public-domain sources; the CSV itself is unchanged
    occ = json.loads((pub / "occupation_ai.json").read_text())["meta"]
    assert occ["notice_file"] == "occupation_ai.NOTICE.txt" and "MIT License" in (pub / occ["notice_file"]).read_text()
    assert (pub / "occupation_ai.csv").read_text().startswith("occ_code,")
    assert not (pub / "jolts_monthly.NOTICE.txt").exists()
    assert {d["name"]: d.get("notice_file") for d in manifest["datasets"]}["wage_growth_monthly"] == "wage_growth_monthly.NOTICE.txt"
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


def test_every_hold_is_listed_once(tmp_path, monkeypatch):
    """Audit 04 (Dec 2026): suppressed_values listed 0 values while anomaly_holds held 21. Every hold
    must be listed exactly once, a reviewed one (Idaho Dec 2025, also held automatically) as reviewed."""
    monkeypatch.setenv("LMM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LMM_WAREHOUSE", str(tmp_path / "wh.duckdb"))
    assert main(["run", "--offline", "--force"]) == 0
    pub = tmp_path / "data" / "public" / "v1"
    holds = json.loads((pub / "anomaly_holds.json").read_text())["holds"]
    listed = json.loads((pub / "suppressed_values.json").read_text())["data"]
    assert holds and len(listed) >= len(holds)
    ids = [r["hold_id"] for r in listed if r["hold_id"]]
    assert sorted(ids) == sorted(h["id"] for h in holds)
    idaho = [r for r in listed if r["fips"] == "16" and r["month"].startswith("2025-12") and r["measure"] == "layoffs_rate"]
    assert len(idaho) == 1 and idaho[0]["status"] == "held after review" and idaho[0]["value"] == 10.9
    assert all(r["reason"] and r["status"] and r["place"] for r in listed)


def test_metro_ai_coverage_uses_total_row(tmp_path, monkeypatch):
    """Audit 19 (Dec 2026): metro shares were ranked among published detailed counts only, with no sign
    of how many jobs those counts miss (Durham: 299,900 of 344,020). The all-occupations total row is
    kept, never summed with its parts, and gives coverage plus a range for the share of all jobs."""
    import duckdb

    monkeypatch.setenv("LMM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LMM_WAREHOUSE", str(tmp_path / "wh.duckdb"))
    assert main(["run", "--offline", "--force"]) == 0
    con = duckdb.connect(str(tmp_path / "wh.duckdb"), read_only=True)
    # staging keeps the total out of the detailed views
    assert con.execute("select count(*) from staging.stg_oews_metro where occ_code = '00-0000'").fetchone()[0] == 0
    assert con.execute("select count(*) from staging.stg_oews_national where occ_code = '00-0000'").fetchone()[0] == 0
    rows = json.loads((tmp_path / "data" / "public" / "v1" / "metro_ai.json").read_text())["data"]
    assert rows
    for r in rows:
        assert r["employment_all"] >= r["employment"]
        assert 0 < r["coverage_pct"] <= 100
        # low bound = top-fifth jobs over all jobs = share among counted jobs x coverage
        assert abs(r["pct_top_fifth_low"] - r["pct_jobs_top_fifth"] * r["coverage_pct"] / 100) < 0.01
        assert r["pct_top_fifth_low"] <= r["pct_top_fifth_high"]


def test_early_county_month_waits_for_the_full_release(tmp_path, monkeypatch):
    """Dec 18 2026: on state-release day the county file held November for Los Angeles County and
    Miami-Dade only. County sums then missed the state totals by 75-90% and the publish gate held the
    site for days; unblocked, the county map would have shown 2 counties. A month newer than the
    newest complete month waits for the full county release."""
    import duckdb

    from lmm.testing_local import COUNTIES, EARLY, LAST

    monkeypatch.setenv("LMM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LMM_WAREHOUSE", str(tmp_path / "wh.duckdb"))
    assert main(["run", "--offline", "--force"]) == 0
    con = duckdb.connect(str(tmp_path / "wh.duckdb"), read_only=True)
    early, last = f"{EARLY[0]}-{EARLY[1]:02d}-01", f"{LAST[0]}-{LAST[1]:02d}-01"
    assert con.execute(f"select count(*) from raw.laus_county where month = date '{early}'").fetchone()[0] == 3
    assert str(con.execute("select max(month) from staging.stg_laus_county").fetchone()[0]) == last
    # history gaps stay: Oct 2025 has no county estimates in the fixture, older months are all kept
    assert con.execute("select count(distinct month) from staging.stg_laus_county").fetchone()[0] == \
        con.execute(f"select count(distinct month) from raw.laus_county where month <= date '{last}'").fetchone()[0]
    rows = con.execute("select fips, month from marts.fct_local_county_latest").fetchall()
    assert {f for f, _ in rows} == set(COUNTIES) and {str(m) for _, m in rows} == {last}
