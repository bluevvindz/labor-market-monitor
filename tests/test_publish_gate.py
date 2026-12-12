"""Audit 03 (Dec 2026): a failed or unvalidated run must never be promoted as a fresh snapshot.

* lmm run: a required (critical) source that fails blocks the export, so public files keep the last
  good version; a non-critical failure still publishes, with that source's real (old) timestamp.
* pipeline.yml's commit step: a run that is not explicitly validated (pipeline failed, or claim
  guards failed or were skipped) leaves the data branch at the last good snapshot and appends only
  its report to run_log.jsonl; only a published run is dispatched to the site build.
"""
import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

from lmm.cli import main

ROOT = Path(__file__).resolve().parents[1]


def _env(tmp_path, monkeypatch):
    monkeypatch.setenv("LMM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LMM_WAREHOUSE", str(tmp_path / "wh.duckdb"))
    return tmp_path / "data"


def _fail(name, monkeypatch):
    import importlib
    mod = importlib.import_module(f"lmm.sources.{name}")

    def boom(cfg, http):
        raise TimeoutError("read timed out")
    monkeypatch.setattr(mod, "run", boom)


@pytest.fixture(scope="module")
def good_run(tmp_path_factory):
    """One good offline run, copied into each test that needs a last-good snapshot."""
    base = tmp_path_factory.mktemp("good")
    mp = pytest.MonkeyPatch()
    mp.setenv("LMM_DATA_DIR", str(base / "data"))
    mp.setenv("LMM_WAREHOUSE", str(base / "wh.duckdb"))
    try:
        assert main(["run", "--offline", "--force"]) == 0
    finally:
        mp.undo()
    return base / "data"


def _copy(src: Path, dst: Path):
    import shutil
    shutil.copytree(src, dst)


def test_critical_failure_blocks_publish(tmp_path, monkeypatch, good_run):
    data = _env(tmp_path, monkeypatch)
    _copy(good_run, data)
    pub = data / "public" / "v1"
    before = {p.name: p.read_bytes() for p in pub.glob("*.json") if p.name != "status.json"}
    state_before = json.loads((data / "state.json").read_text())["sources"]["bls"]["last_success_at"]
    _fail("bls", monkeypatch)
    assert main(["run", "--offline", "--force"]) == 1
    report = json.loads((data / "run_report.json").read_text())
    assert report["gate"] == "blocked" and report["published"] is False and report["status"] == "failed"
    assert "export" not in report
    assert any("required source failed: bls" in e["message"] for e in report["dbt"]["errors"])
    after = {p.name: p.read_bytes() for p in pub.glob("*.json") if p.name != "status.json"}
    assert after == before, "a blocked run must leave every public file at the last good version"
    st = json.loads((data / "state.json").read_text())["sources"]["bls"]
    assert st["last_success_at"] == state_before and st["status"] == "failed"


def test_noncritical_failure_publishes_with_real_timestamp(tmp_path, monkeypatch, good_run):
    data = _env(tmp_path, monkeypatch)
    _copy(good_run, data)
    before = json.loads((data / "state.json").read_text())["sources"]["indeed"]
    _fail("indeed", monkeypatch)
    assert main(["run", "--offline", "--force"]) == 0
    report = json.loads((data / "run_report.json").read_text())
    assert report["gate"] == "passed" and report["published"] is True and report["status"] == "degraded"
    after = json.loads((data / "state.json").read_text())["sources"]["indeed"]
    # the failed source keeps its last real success and data date: nothing claims it is fresh
    assert after["last_success_at"] == before["last_success_at"]
    assert after.get("last_data_date") == before.get("last_data_date")


def test_not_due_source_keeps_its_timestamp(tmp_path, monkeypatch, good_run):
    data = _env(tmp_path, monkeypatch)
    _copy(good_run, data)
    before = json.loads((data / "state.json").read_text())["sources"]["bls"]["last_success_at"]
    assert main(["run", "--offline"]) == 0   # no --force: everything fetched minutes ago is not due
    report = json.loads((data / "run_report.json").read_text())
    assert report["ingest"]["bls"]["status"] == "not_due"
    assert json.loads((data / "state.json").read_text())["sources"]["bls"]["last_success_at"] == before


# ------------------------------------------------------------------ the workflow's commit step

def _commit_step() -> dict:
    wf = yaml.safe_load((ROOT / ".github/workflows/pipeline.yml").read_text())
    return next(s for s in wf["jobs"]["run"]["steps"] if s.get("id") == "commit")


def _commit_script() -> str:
    return _commit_step()["run"]


def _run_ok(run_outcome, claims_outcome) -> str:
    """Evaluate the step's RUN_OK expression the way Actions does (only == and && are used)."""
    expr = _commit_step()["env"]["RUN_OK"]
    m = re.fullmatch(r"\$\{\{\s*steps\.run\.outcome == 'success' && steps\.claims\.outcome == 'success'\s*\}\}", expr)
    assert m, f"RUN_OK changed shape, update this test: {expr}"
    return "true" if run_outcome == "success" and claims_outcome == "success" else "false"


def _git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _setup_branch(tmp_path):
    """A bare 'origin' with a data branch holding a last good snapshot, checked out as ./data."""
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", str(origin))
    seed = tmp_path / "seed"
    seed.mkdir()
    _git(seed, "init", "-q", "-b", "data")
    for k, v in {"user.name": "t", "user.email": "t@example.com"}.items():
        _git(seed, "config", k, v)
    (seed / "public").mkdir()
    (seed / "public" / "x.json").write_text('{"v": "good"}')
    (seed / "state.json").write_text('{"bls": "old"}')
    (seed / "run_report.json").write_text(json.dumps({"run_at": "good", "published": True}))
    (seed / "run_log.jsonl").write_text('{"run_at": "good"}\n')
    _git(seed, "add", "-A")
    _git(seed, "commit", "-q", "-m", "good")
    _git(seed, "push", "-q", str(origin), "data")
    work = tmp_path / "data"  # the step runs `cd data` from the workspace
    _git(tmp_path, "clone", "-q", "-b", "data", str(origin), str(work))
    for k, v in {"user.name": "t", "user.email": "t@example.com"}.items():
        _git(work, "config", k, v)
    # this run's (uncommitted) results
    (work / "public" / "x.json").write_text('{"v": "new"}')
    (work / "public" / "y.json").write_text('{"v": "new file"}')
    (work / "state.json").write_text('{"bls": "advanced"}')
    (work / "run_report.json").write_text(json.dumps({"run_at": "this run", "published": True}))
    return origin, work


def _run_commit(tmp_path, run_outcome, claims_outcome, crashed=False):
    origin, work = _setup_branch(tmp_path)
    if crashed:
        (work / "run_report.json").unlink()   # the run step deletes it first; a crash writes none
    script = _commit_script()
    script = script.replace("${{ github.run_id }}", "42")
    script = script.replace("${{ steps.run.outcome }}", run_outcome).replace("${{ steps.claims.outcome }}", claims_outcome)
    script = script.replace("git push -f origin", f"git push -f {origin}")
    assert "${{" not in script, re.findall(r"\$\{\{[^}]*\}\}", script)
    runner = tmp_path / "runner"
    runner.mkdir()
    env = {**os.environ, "RUNNER_TEMP": str(runner), "RUN_OK": _run_ok(run_outcome, claims_outcome)}
    r = subprocess.run(["bash", "-e", "-c", script], cwd=work.parent, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    # what reached the data branch
    out = tmp_path / "check"
    _git(tmp_path, "clone", "-q", "-b", "data", str(origin), str(out))
    return out, work, runner


@pytest.mark.parametrize("run_outcome,claims_outcome", [("failure", "skipped"), ("success", "failure"),
                                                        ("success", "skipped"), ("cancelled", "skipped")])
def test_unvalidated_run_keeps_last_good_snapshot(tmp_path, run_outcome, claims_outcome):
    out, work, runner = _run_commit(tmp_path, run_outcome, claims_outcome)
    assert json.loads((out / "public" / "x.json").read_text()) == {"v": "good"}
    assert not (out / "public" / "y.json").exists()
    assert json.loads((out / "state.json").read_text()) == {"bls": "old"}, "source timestamps must not advance"
    assert json.loads((out / "run_report.json").read_text())["run_at"] == "good"
    log = (out / "run_log.jsonl").read_text().splitlines()
    assert json.loads(log[-1])["run_at"] == "this run", "the held run is still logged"
    assert not (runner / "published").exists(), "a held run must not be dispatched to the site"
    # the alert step still reads this run's report from the worktree
    assert json.loads((work / "run_report.json").read_text())["run_at"] == "this run"


def test_validated_run_publishes(tmp_path):
    out, _, runner = _run_commit(tmp_path, "success", "success")
    assert json.loads((out / "public" / "x.json").read_text()) == {"v": "new"}
    assert (out / "public" / "y.json").exists()
    assert json.loads((out / "state.json").read_text()) == {"bls": "advanced"}
    assert (runner / "published").exists()


def test_site_dispatch_requires_published_snapshot():
    wf = yaml.safe_load((ROOT / ".github/workflows/pipeline.yml").read_text())
    step = next(s for s in wf["jobs"]["run"]["steps"] if s.get("name", "").startswith("Rebuild the site"))
    assert '-f "$RUNNER_TEMP/published"' in step["run"]
    site = yaml.safe_load((ROOT / ".github/workflows/site.yml").read_text())
    names = [s.get("name") for s in site["jobs"]["build"]["steps"]]
    assert "Require a validated snapshot" in names
    assert names.index("Require a validated snapshot") < names.index("Build")


def test_crashed_run_keeps_last_good_report_and_alerts_as_crash(tmp_path):
    out, work, runner = _run_commit(tmp_path, "failure", "skipped", crashed=True)
    assert json.loads((out / "run_report.json").read_text())["run_at"] == "good"
    assert json.loads((out / "public" / "x.json").read_text()) == {"v": "good"}
    # no stale 'ok' report left for the alert step, which then reports a crash instead of 'recovered'
    assert not (work / "run_report.json").exists()
    assert not (runner / "published").exists()


def test_run_step_clears_the_old_report():
    wf = yaml.safe_load((ROOT / ".github/workflows/pipeline.yml").read_text())
    step = next(s for s in wf["jobs"]["run"]["steps"] if s.get("id") == "run")
    assert step["run"].index("rm -f data/run_report.json") < step["run"].index("python -m lmm run")


def test_failed_first_run_publishes_nothing(tmp_path):
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", str(origin))
    work = tmp_path / "data"
    _git(tmp_path, "init", "-q", "-b", "data-new", str(work))
    (work / "run_report.json").write_text(json.dumps({"run_at": "first"}))
    script = _commit_script().replace("${{ github.run_id }}", "1").replace("${{ steps.run.outcome }}", "failure")
    script = script.replace("${{ steps.claims.outcome }}", "skipped").replace("git push -f origin", f"git push -f {origin}")
    runner = tmp_path / "runner"
    runner.mkdir()
    r = subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, capture_output=True, text=True,
                       env={**os.environ, "RUNNER_TEMP": str(runner), "RUN_OK": _run_ok("failure", "skipped")})
    assert r.returncode == 0, r.stderr
    assert not (runner / "published").exists()
    assert _git(tmp_path, "--git-dir", str(origin), "branch", "--list") == ""
