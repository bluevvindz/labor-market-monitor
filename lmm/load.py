"""Load raw Parquet into the warehouse `raw` schema (DuckDB or Postgres/Neon).

RAW_SCHEMAS is the contract between ingestion and dbt: every raw table
always exists with these columns and types, even before its source has
ever succeeded (e.g. Keepa while disabled), so dbt never breaks on a
missing file and type drift in a source shows up as a load error here.
"""
from __future__ import annotations

import io
import os
from pathlib import Path

import pandas as pd

from lmm.core import REPO_ROOT, log, table_root

T, D, INT, DATE, TS = "text", "double", "bigint", "date", "timestamptz"

RAW_SCHEMAS: dict[str, dict[str, str]] = {
    "bls_series": {"series_id": T, "year": INT, "period": T, "month": DATE, "value": D,
                   "footnotes": T, "fetched_at": TS},
    "indeed_postings": {"date": DATE, "variable": T, "index_sa": D, "index_nsa": D, "fetched_at": TS},
    "indeed_sector": {"date": DATE, "variable": T, "sector": T, "index_sa": D, "fetched_at": TS},
    "indeed_state": {"date": DATE, "state": T, "index_sa": D, "fetched_at": TS},
    "indeed_metro": {"date": DATE, "metro": T, "cbsa_code": T, "index_sa": D, "fetched_at": TS},
    "indeed_ai": {"date": DATE, "ai_share_pct": D, "fetched_at": TS},
    **{t: {"year": INT, "area": T, "area_title": T, "area_type": T, "occ_code": T, "occ_title": T, "o_group": T,
           "tot_emp": D, "emp_prse": D, "jobs_1000": D, "loc_quotient": D, "h_median": D, "a_median": D,
           "a_mean": D, "fetched_at": TS} for t in ("oews_national", "oews_metro")},
    "claims_national": {"week_ending": DATE, "ic_nsa": D, "ic_sf": D, "ic_sa": D, "cc_nsa": D, "cc_sf": D, "cc_sa": D,
                        "iur_nsa": D, "iur_sa": D, "covered_emp": D, "fetched_at": TS},
    "claims_state": {"state": T, "week_ending": DATE, "reflect_week": DATE, "initial_claims": D, "continued_claims": D,
                     "covered_emp": D, "fetched_at": TS},
    "qcew_areas": {"area_fips": T, "own_code": INT, "agglvl_code": INT, "year": INT, "qtr": INT, "disclosure_code": T,
                   "qtrly_estabs": D, "month1_emplvl": D, "month2_emplvl": D, "month3_emplvl": D,
                   "total_qtrly_wages": D, "avg_wkly_wage": D, "oty_month3_emplvl_pct_chg": D,
                   "oty_avg_wkly_wage_pct_chg": D, "fetched_at": TS},
    "qcew_titles": {"area_fips": T, "area_title": T, "fetched_at": TS},
    "bfs": {"series": T, "geo": T, "month": DATE, "value": D, "fetched_at": TS},
    "wage_tracker": {"series": T, "smoothing": T, "month": DATE, "value": D, "fetched_at": TS},
    "anomaly_holds": {"hold_id": T, "source_table": T, "kind": T, "column_name": T, "period": DATE, "value": D,
                      "series_key": T, "place": T, "fips": T, "measure": T, "measure_label": T, "previous": D, "ratio": D,
                      "first_flagged": TS, "publisher": T, "reason": T},
    **{t: {"area_code": T, "measure": T, "seasonal": T, "month": DATE, "value": D, "preliminary": T, "fetched_at": TS}
       for t in ("laus_state", "laus_metro", "laus_county")},
    "laus_areas": {"area_type": T, "area_code": T, "area_name": T, "fetched_at": TS},
    "sae": {"state_fips": T, "area_code": T, "industry_code": T, "seasonal": T, "month": DATE, "value": D,
            "preliminary": T, "fetched_at": TS},
    "sae_areas": {"kind": T, "code": T, "name": T, "fetched_at": TS},
    "stalt": {"fips": T, "area": T, "start_year": INT, "start_qtr": INT, "end_year": INT, "end_qtr": INT, "period_label": T, "excludes_oct_2025": INT,
              "month": DATE, **{c: D for c in ("u1", "u2", "u3", "u4", "u5", "u6", "unemployed_15w", "job_losers",
                                                "discouraged", "marginally_attached", "part_time_economic",
                                                "labor_force", "employed", "unemployed")}, "fetched_at": TS},
    "qcew_industry": {"area_fips": T, "industry_code": T, "agglvl_code": INT, "year": INT, "qtr": INT,
                      "disclosure_code": T, "qtrly_estabs": D, "month3_emplvl": D, "avg_wkly_wage": D,
                      "lq_month3_emplvl": D, "suppressed": INT, "fetched_at": TS},
    "pipeline_state": {"source": T, "enabled": T, "critical": T, "status": T, "last_attempt_at": TS,
                       "last_success_at": TS, "last_data_date": DATE, "rows": INT, "consecutive_failures": INT,
                       "stale_after_hours": D, "is_stale": T, "last_error": T},
}

DUCK_TYPES = {T: "VARCHAR", D: "DOUBLE", INT: "BIGINT", DATE: "DATE", TS: "TIMESTAMPTZ"}
PG_TYPES = {T: "text", D: "double precision", INT: "bigint", DATE: "date", TS: "timestamptz"}


def target() -> str:
    return "neon" if os.environ.get("NEON_DATABASE_URL") else "duckdb"


def warehouse_path() -> Path:
    p = Path(os.environ.get("LMM_WAREHOUSE", REPO_ROOT / "warehouse" / "lmm.duckdb"))
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def read_state_table() -> pd.DataFrame:
    from lmm.cli import stale_sources
    from lmm.core import State, load_sources_config

    st, cfg = State(), load_sources_config()
    stale_names = {x["source"] for x in stale_sources()}
    rows = []
    for name, c in cfg.items():
        s = st.source(name)
        stale_after = float(c.get("stale_after_hours") or 0)
        rows.append({"source": name, "enabled": str(bool(c.get("enabled"))).lower(),
                     "critical": str(bool(c.get("critical"))).lower(), "status": s.get("status", "never_run"),
                     "last_attempt_at": s.get("last_attempt_at"), "last_success_at": s.get("last_success_at"),
                     "last_data_date": s.get("last_data_date"), "rows": s.get("rows"),
                     "consecutive_failures": s.get("consecutive_failures", 0),
                     "stale_after_hours": stale_after,
                     "is_stale": str(name in stale_names).lower(),
                     "last_error": s.get("last_error")})
    return pd.DataFrame(rows, columns=list(RAW_SCHEMAS["pipeline_state"]))


def read_raw(table: str, holds: dict | None = None) -> pd.DataFrame:
    cols = RAW_SCHEMAS[table]
    if table == "pipeline_state":
        return coerce(read_state_table(), cols)
    if table == "anomaly_holds":
        from lmm.anomaly import holds_table
        return coerce(holds_table(), cols)
    files = sorted(table_root(table).glob("*.parquet"))
    frames = [pd.read_parquet(f) for f in files]
    frames = [f for f in frames if not f.empty]
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=list(cols))
    for c in cols:
        if c not in df.columns:
            df[c] = None
    if holds and holds.get(table):
        from lmm.anomaly import drop_held
        df = drop_held(table, df, holds[table])  # values the anomaly check holds for review stay out
    return coerce(df[list(cols)], cols)


def coerce(df: pd.DataFrame, cols: dict[str, str]) -> pd.DataFrame:
    """Normalise dtypes to the contract (e.g. ints that pandas made float because of NaN)."""
    df = df.copy()
    for c, t in cols.items():
        if t == INT:
            df[c] = pd.to_numeric(df[c], errors="coerce").round().astype("Int64")
        elif t == D:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        elif t == DATE:
            df[c] = pd.to_datetime(df[c], errors="coerce").dt.date
        elif t == TS:
            df[c] = pd.to_datetime(df[c], errors="coerce", utc=True, format="ISO8601")
        else:
            df[c] = df[c].astype("string")
    return df


def load_duckdb() -> dict[str, int]:
    import duckdb

    from lmm.anomaly import active_holds
    holds = active_holds()
    con = duckdb.connect(str(warehouse_path()))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    counts = {}
    for table, cols in RAW_SCHEMAS.items():
        df = read_raw(table, holds)
        select = ", ".join(f'TRY_CAST("{c}" AS {DUCK_TYPES[t]}) AS "{c}"' for c, t in cols.items())
        con.register("src_df", df)
        con.execute(f"CREATE OR REPLACE TABLE raw.{table} AS SELECT {select} FROM src_df")
        con.unregister("src_df")
        counts[table] = len(df)
    con.close()
    return counts


def load_postgres() -> dict[str, int]:
    import psycopg2

    from lmm.anomaly import active_holds
    holds = active_holds()
    conn = psycopg2.connect(os.environ["NEON_DATABASE_URL"])
    counts = {}
    with conn:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS raw")
            for table, cols in RAW_SCHEMAS.items():
                df = read_raw(table, holds)
                ddl = ", ".join(f'"{c}" {PG_TYPES[t]}' for c, t in cols.items())
                # load into a staging table, then swap, so readers never see a half-loaded table
                cur.execute(f"DROP TABLE IF EXISTS raw.{table}__load")
                cur.execute(f"CREATE TABLE raw.{table}__load ({ddl})")
                buf = io.StringIO()
                df.to_csv(buf, index=False, header=False, na_rep="\\N")
                buf.seek(0)
                cur.copy_expert(f"COPY raw.{table}__load FROM STDIN WITH (FORMAT csv, NULL '\\N')", buf)
                cur.execute(f"DROP TABLE IF EXISTS raw.{table} CASCADE")
                cur.execute(f"ALTER TABLE raw.{table}__load RENAME TO {table}")
                counts[table] = len(df)
    conn.close()
    return counts


def load() -> dict[str, int]:
    counts = load_postgres() if target() == "neon" else load_duckdb()
    log.info("loaded raw tables into %s: %s", target(), counts)
    return counts
