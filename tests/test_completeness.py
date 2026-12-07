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
