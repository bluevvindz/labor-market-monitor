"""Command line entry point: `python -m lmm <command>`.

  run        ingest due sources -> load -> dbt build -> (gate) -> export -> report
  ingest     only ingest (respects cadence unless --force)
  load       load raw Parquet into the warehouse raw schema
  transform  dbt build
  export     write data/public/v1 from the marts

Exit code is non-zero only when the run FAILED: the publish gate blocked
(dbt errors) or a critical source failed. Degraded runs (a non-critical
source failed or a source went stale) exit 0 but are flagged in
data/run_report.json, which the workflow turns into a GitHub issue.
"""
from __future__ import annotations

import argparse
import importlib
import json
import logging
import os
import sys
import traceback

from lmm.core import Http, SourceResult, State, data_dir, load_sources_config, log, utcnow

ORDER = ["bls", "indeed", "oews", "claims", "qcew", "bfs", "wage_tracker", "laus", "sae", "qcew_industry", "stalt"]


def make_http(offline: bool):
    if offline:
        from lmm.testing import FixtureHttp
        return FixtureHttp()
    return Http()


def missing_secret(c: dict) -> str | None:
    """Name of the env var a source needs but doesn't have (e.g. a paid key not added yet)."""
    env = c.get("requires_env")
    return env if env and not os.environ.get(env) else None


def ingest(only: list[str] | None, force: bool, offline: bool) -> dict:
    cfg, state = load_sources_config(), State()
    http = make_http(offline)
    results = {}
    for name in ORDER:
        c = cfg.get(name, {})
        if only and name not in only:
            continue
        if not c.get("enabled") and not (only and force):
            results[name] = {"status": "disabled"}
            continue
        if missing_secret(c) and not offline:
            # Waiting for a secret is a setup state, not a failure: no alert.
            results[name] = {"status": "waiting_for_secret", "secret": missing_secret(c)}
            continue
        since = state.hours_since_success(name)
        if not force and since is not None and since < float(c.get("cadence_hours", 0)):
            results[name] = {"status": "not_due", "hours_since_success": round(since, 2)}
            continue
        s = state.source(name)
        s["last_attempt_at"] = utcnow().isoformat()
        try:
            mod = importlib.import_module(f"lmm.sources.{name}")
            res: SourceResult = mod.run(c, http)
            s.update({"status": "ok", "last_success_at": utcnow().isoformat(), "rows": res.rows,
                      "consecutive_failures": 0, "last_error": None, "detail": res.detail})
            if res.last_data_date:
                s["last_data_date"] = res.last_data_date
            results[name] = {"status": "ok", "rows": res.rows, "detail": res.detail}
            log.info("%s: ok (%s rows) %s", name, res.rows, json.dumps(res.detail, default=str)[:3000])
        except Exception as e:  # isolate: one source failing never stops the others
            s.update({"status": "failed", "last_error": f"{type(e).__name__}: {e}"[:1000],
                      "consecutive_failures": int(s.get("consecutive_failures", 0)) + 1})
            results[name] = {"status": "failed", "error": s["last_error"], "critical": bool(c.get("critical"))}
            log.error("%s: FAILED %s\n%s", name, e, traceback.format_exc(limit=3))
        state.save()
    return results


def data_age_days(state, name: str) -> float | None:
    """Days from the source's newest data date to now (None if it has none)."""
    import datetime as dt
    d = state.source(name).get("last_data_date")
    if not d:
        return None
    try:
        day = dt.date.fromisoformat(str(d)[:10])
    except ValueError:
        return None
    return (utcnow().date() - day).days


def stale_sources() -> list[dict]:
    """Sources not fetched successfully for stale_after_hours, or whose newest data date is older than
    max_data_age_days: fetches can keep succeeding while the publisher has stopped updating."""
    cfg, state = load_sources_config(), State()
    out = []
    for name, c in cfg.items():
        if not c.get("enabled") or missing_secret(c):
            continue
        limit = float(c.get("stale_after_hours") or 0)
        h = state.hours_since_success(name)
        age, max_age = data_age_days(state, name), float(c.get("max_data_age_days") or 0)
        fetch_stale = limit > 0 and (h is None or h > limit)
        data_stale = max_age > 0 and age is not None and age > max_age
        if fetch_stale or data_stale:
            out.append({"source": name, "hours_since_success": None if h is None else round(h, 1),
                        "stale_after_hours": limit, "last_error": state.source(name).get("last_error"),
                        "reason": "fetch" if fetch_stale else "data_age",
                        "last_data_date": state.source(name).get("last_data_date"), "data_age_days": age,
                        "max_data_age_days": max_age})
    return out


def waiting_without_data(ingest_results: dict, loaded: dict) -> tuple[str, ...]:
    """Sources waiting for a secret whose raw tables hold no rows yet. A missing secret is a setup
    state, not a failure, so their marts' minimum-row tests must not block the other sources."""
    out = []
    for name, r in ingest_results.items():
        if r.get("status") != "waiting_for_secret":
            continue
        tables = {t: n for t, n in (loaded or {}).items() if t == name or t.startswith(name + "_")}
        if not any(tables.values()):
            out.append(name)
    return tuple(out)


def recent_holds(anomalies: dict, days: int = 30) -> list[dict]:
    """Holds flagged in the last `days` days. Older unreviewed holds stay held and listed on the Data
    page, but stop keeping the run 'degraded', so one unreviewed blip doesn't hold the alert open forever."""
    import datetime as dt
    cut = utcnow() - dt.timedelta(days=days)
    return [h for h in anomalies.get("holds", []) if dt.datetime.fromisoformat(h.get("first_flagged", "1970-01-01T00:00:00+00:00")) >= cut]


def cmd_run(args) -> int:
    from lmm import export as exp
    from lmm import load as ld
    from lmm import transform as tr

    report: dict = {"run_at": utcnow().isoformat(), "target": ld.target(), "published": False}
    report["ingest"] = ingest(args.only, args.force, args.offline)
    from lmm import anomaly
    report["anomalies"] = anomaly.run()  # holds values far outside their series' usual moves; never blocks
    try:
        report["load"] = ld.load()
        from lmm import completeness
        report["completeness"] = completeness.check(report["load"])
        if report["completeness"]:
            for p in report["completeness"]:
                log.error("completeness: %s", p["detail"])
            raise RuntimeError("raw data incomplete: " + "; ".join(p["table"] for p in report["completeness"]))
        report["dbt"] = tr.build(golden=not args.offline, waiting=waiting_without_data(report["ingest"], report["load"]))
    except Exception as e:
        report["dbt"] = {"ok": False, "errors": [{"node": "load/transform", "message": str(e)[:1000]}]}
    # A required (critical) source that failed this run blocks the publish too: the public files,
    # the raw snapshot and each source's timestamps then stay at the last good run (the workflow
    # commits only the run log), so a timeout can never be promoted as a fresh release (audit 03).
    critical_failed = [n for n, r in report["ingest"].items() if r.get("status") == "failed" and r.get("critical")]
    if critical_failed and report["dbt"].get("ok"):
        report["dbt"] = {**report["dbt"], "ok": False,
                         "errors": [{"node": "ingest", "message": "required source failed: " + ", ".join(critical_failed)}]}
    if report["dbt"].get("ok"):
        if not args.no_publish:
            report["export"] = exp.export()
            report["published"] = True
        report["gate"] = "passed"
    else:
        report["gate"] = "blocked"
        log.error("publish gate BLOCKED: public data left at last good version")
    report["stale"] = stale_sources()
    other_failed = [n for n, r in report["ingest"].items() if r.get("status") == "failed" and not r.get("critical")]
    if report["gate"] == "blocked" or critical_failed:
        report["status"] = "failed"
    elif other_failed or report["stale"] or recent_holds(report["anomalies"]) or report["anomalies"].get("error"):
        report["status"] = "degraded"
    else:
        report["status"] = "ok"
    report["failed_sources"] = critical_failed + other_failed
    exp.write_status(report)
    (data_dir() / "run_report.json").write_text(json.dumps(report, indent=2, default=str))
    log.info("run status: %s (gate %s, failed sources %s, stale %s)", report["status"], report["gate"],
             report["failed_sources"], [s["source"] for s in report["stale"]])
    return 1 if report["status"] == "failed" else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="lmm")
    p.add_argument("command", choices=["run", "ingest", "load", "transform", "export"])
    p.add_argument("--only", type=lambda s: [x.strip() for x in s.split(",") if x.strip()], default=None,
                   help="comma-separated source names")
    p.add_argument("--force", action="store_true", help="ignore cadence (and enable flags when used with --only)")
    p.add_argument("--offline", action="store_true", help="serve fixture payloads instead of calling the network")
    p.add_argument("--no-publish", action="store_true", help="build and test but do not export public files")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s", stream=sys.stdout)
    if args.command == "run":
        return cmd_run(args)
    if args.command == "ingest":
        res = ingest(args.only, args.force, args.offline)
        print(json.dumps(res, indent=2, default=str))
        return 1 if any(r.get("status") == "failed" for r in res.values()) else 0
    if args.command == "load":
        from lmm.load import load
        print(load())
        return 0
    if args.command == "transform":
        from lmm.transform import build
        s = build()
        print(json.dumps({k: v for k, v in s.items() if k != "warnings"}, indent=2))
        return 0 if s["ok"] else 1
    if args.command == "export":
        from lmm.export import export
        print(export())
        return 0
    return 2
