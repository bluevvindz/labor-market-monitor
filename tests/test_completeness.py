from lmm import completeness


def test_shrink_over_25_percent_blocks(monkeypatch):
    monkeypatch.setattr(completeness, "ever_succeeded", lambda s: True)
    problems = completeness.check({"bls_series": 70, "indeed_metro": 100}, previous={"bls_series": 100, "indeed_metro": 100})
    assert [p["table"] for p in problems] == ["bls_series"]


def test_zero_rows_after_success_blocks_and_accept_drops_overrides(monkeypatch):
    monkeypatch.setattr(completeness, "ever_succeeded", lambda s: True)
    assert completeness.check({"indeed_ai": 0}, previous={})
    monkeypatch.setenv("LMM_ACCEPT_DROPS", "indeed_ai")
    assert not completeness.check({"indeed_ai": 0}, previous={"indeed_ai": 10})


def test_source_with_stalled_data_is_stale_although_fetches_succeed(tmp_path, monkeypatch):
    # Hiring Lab stopped publishing after 13 Nov 2026; every fetch still succeeded, so the old
    # fetch-based check never fired. The data-age check must.
    import datetime as dt

    from lmm import cli
    from lmm.core import State, utcnow
    monkeypatch.setenv("LMM_DATA_DIR", str(tmp_path / "data"))
    st = State()
    now = utcnow()
    for name in cli.load_sources_config():
        st.source(name).update({"last_success_at": now.isoformat(), "status": "ok",
                                "last_data_date": (now.date() - dt.timedelta(days=5)).isoformat()})
    st.source("indeed")["last_data_date"] = (now.date() - dt.timedelta(days=27)).isoformat()
    st.save()
    stale = {s["source"]: s for s in cli.stale_sources()}
    assert "indeed" in stale and stale["indeed"]["reason"] == "data_age" and stale["indeed"]["data_age_days"] == 27
    assert "claims" not in stale and "bls" not in stale
