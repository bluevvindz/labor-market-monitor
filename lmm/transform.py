"""Run dbt against the active target and summarise results."""
from __future__ import annotations

import json
import os
import subprocess
from urllib.parse import unquote, urlparse

from lmm.core import REPO_ROOT, log
from lmm.load import target, warehouse_path

DBT_DIR = REPO_ROOT / "transform"


def dbt_env(golden: bool = True) -> dict[str, str]:
    env = dict(os.environ)
    # Golden figures are real BLS numbers; fixture (offline) data can't match them.
    env["LMM_GOLDEN"] = "1" if golden else "0"
    env["LMM_DBT_TARGET"] = target()
    env["LMM_WAREHOUSE"] = str(warehouse_path())
    env.setdefault("DBT_SEND_ANONYMOUS_USAGE_STATS", "false")
    if target() == "neon":
        u = urlparse(os.environ["NEON_DATABASE_URL"])
        env.update({"NEON_HOST": u.hostname or "", "NEON_PORT": str(u.port or 5432),
                    "NEON_USER": unquote(u.username or ""), "NEON_PASSWORD": unquote(u.password or ""),
                    "NEON_DBNAME": (u.path or "/postgres").lstrip("/") or "postgres"})
        if "sslmode=disable" in (u.query or ""):
            env["NEON_SSLMODE"] = "disable"
    return env


def run_dbt(*args: str, golden: bool = True, waiting: tuple[str, ...] = ()) -> subprocess.CompletedProcess:
    cmd = ["dbt", *args, "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)]
    if waiting:
        # sources still waiting for a secret and holding no data: their row-count tests switch off
        cmd += ["--vars", json.dumps({"waiting_sources": sorted(waiting)})]
    log.info("running %s", " ".join(cmd))
    return subprocess.run(cmd, env=dbt_env(golden), cwd=DBT_DIR, text=True, capture_output=True)


def summarize(results_path) -> dict:
    data = json.loads(results_path.read_text())
    out = {"errors": [], "warnings": [], "passed": 0, "models": 0, "tests": 0}
    for r in data.get("results", []):
        uid, status = r.get("unique_id", ""), r.get("status")
        kind = uid.split(".")[0]
        if kind == "model":
            out["models"] += 1
        if kind == "test":
            out["tests"] += 1
        if status in ("error", "fail", "runtime error"):
            out["errors"].append({"node": uid, "status": status, "message": (r.get("message") or "")[:500],
                                  "failures": r.get("failures"), "relation": r.get("relation_name")})
        elif status == "warn":
            out["warnings"].append({"node": uid, "message": (r.get("message") or "")[:300],
                                    "failures": r.get("failures")})
        else:
            out["passed"] += 1
    return out


def build(golden: bool = True, waiting: tuple[str, ...] = ()) -> dict:
    proc = run_dbt("build", golden=golden, waiting=waiting)
    tail = "\n".join(proc.stdout.splitlines()[-40:])
    results = DBT_DIR / "target" / "run_results.json"
    summary = summarize(results) if results.exists() else {"errors": [{"node": "dbt", "message": tail}],
                                                             "warnings": [], "passed": 0}
    summary["ok"] = proc.returncode == 0 and not summary["errors"]
    summary["target"] = target()
    summary["waiting_sources"] = sorted(waiting)
    if not summary["ok"]:
        log.error("dbt build failed:\n%s\n%s", tail, proc.stderr[-2000:])
        for e in summary["errors"]:
            rows = failing_rows(e.get("relation"))
            if rows:
                e["rows"] = rows
                log.error("failing rows for %s (first %d shown): %s", e["node"].split(".")[-1], len(rows), rows)
    else:
        log.info("dbt build ok: %s models, %s tests, %s warnings",
                 summary.get("models"), summary.get("tests"), len(summary["warnings"]))
    return summary


def failing_rows(relation: str | None, limit: int = 15) -> list[dict]:
    """The first rows a failed test stored (store_failures), so an alert names what broke.
    Only public, aggregate data reaches these tables."""
    if not relation:
        return []
    sql = f"select * from {relation} limit {limit}"
    try:
        if target() == "neon":
            import psycopg2
            with psycopg2.connect(os.environ["NEON_DATABASE_URL"]) as con, con.cursor() as cur:
                cur.execute(sql)
                cols = [d[0] for d in cur.description]
                return [{c: str(v) for c, v in zip(cols, row, strict=True)} for row in cur.fetchall()]
        import duckdb
        con = duckdb.connect(str(warehouse_path()), read_only=True)
        try:
            df = con.execute(sql).df()
        finally:
            con.close()
        return [{k: str(v) for k, v in r.items()} for r in df.to_dict("records")]
    except Exception as exc:  # never let diagnostics break the run
        log.warning("could not read failing rows from %s: %s", relation, exc)
        return []
