"""
Stage 2 — Load lake -> warehouse.

Reads the partitioned Parquet that Stage 1 landed in the MinIO bronze lake and
materializes it into the DuckDB `bronze` schema. Called by `make load-warehouse`.

The lake is append-only and immutable (full history lives across the date/run
partitions). This step reconstructs the *current state* per table:

  - incremental tables: dedupe by primary key, keep the latest cursor value
  - full tables:        load the latest snapshot as-is

DuckDB reads the Parquet directly from MinIO via the httpfs extension — no
intermediate download. Downstream, dbt builds silver (light transform) and gold
(business logic) on top of these bronze tables.
"""

import os
import sys

import duckdb

sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from source_systems import all_tables

# ── Connections ─────────────────────────────────────────────────────────────────
DUCKDB_PATH    = os.getenv("DUCKDB_PATH", "transform/dbt/retail.duckdb")
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS   = os.getenv("MINIO_ROOT_USER", "minioadmin")
MINIO_SECRET   = os.getenv("MINIO_ROOT_PASSWORD", "minioadmin")
BRONZE_BUCKET  = os.getenv("BRONZE_BUCKET", "bronze")
# One lake root, two backends. Unset it and nothing changes: the default is the
# MinIO bucket this has always read. Point it at a directory for a host-side run
# without the compose stack. Nothing else in this module branches on it.
LAKE_ROOT      = os.getenv("OMEGA_LAKE_ROOT", f"s3://{BRONZE_BUCKET}")

# table -> (source dataset, primary_key, cursor) for current-state reconstruction.
# Drop (Source B) tables dedupe by PK keeping the latest landed copy (_loaded_at);
# composite PKs are passed as a comma-separated column list.
# See run_pipelines.MYSQL_FULL: only orders is incremental. The mutable dimensions land as
# full snapshots so edits propagate and freshness stays meaningful.
INCREMENTAL = {
    "orders": ("mysql", "order_id", "updated_at"),
}

# The legacy "drop" Source-B datasets are retired — each is superseded by a real source
# system (see run_pipelines.land_source_systems). Their bronze tables are dropped by
# _retire_legacy() so no stale relation can be picked up by dbt.
LEGACY_DROP_TABLES = [
    "drop_campaigns", "drop_campaign_spends", "drop_campaign_attribution", "drop_stores",
    "drop_inventory_snapshots", "drop_store_sales", "drop_product_costs", "drop_promotions",
]

# table -> source dataset for full snapshots (no cursor)
FULL = {
    "customers":                         "mysql",
    "products":                          "mysql",
    "sellers":                           "mysql",
    "order_items":                       "mysql",
    "order_payments":                    "mysql",
    "order_reviews":                     "mysql",
    "geolocation":                       "mysql",
    "product_category_name_translation": "mysql",
}


def _connect() -> duckdb.DuckDBPyConnection:
    conn = duckdb.connect(DUCKDB_PATH)
    if not LAKE_ROOT.startswith("s3://"):
        return conn  # local lake: no object store to configure
    conn.execute("INSTALL httpfs; LOAD httpfs;")
    conn.execute(f"SET s3_endpoint='{MINIO_ENDPOINT}';")
    conn.execute(f"SET s3_access_key_id='{MINIO_ACCESS}';")
    conn.execute(f"SET s3_secret_access_key='{MINIO_SECRET}';")
    conn.execute("SET s3_use_ssl=false;")
    conn.execute("SET s3_url_style='path';")
    conn.execute("SET s3_region='us-east-1';")  # ignored by MinIO, required by client
    return conn


def _glob(source: str, table: str) -> str:
    # Recursive across date=.../run=.../ and plan_version=.../ partitions.
    return f"{LAKE_ROOT.rstrip('/')}/{source}/{table}/**/*.parquet"


def _has_files(conn: duckdb.DuckDBPyConnection, pattern: str) -> bool:
    try:
        return conn.execute("SELECT count(*) FROM glob(?)", [pattern]).fetchone()[0] > 0
    except duckdb.Error:
        return False


def load() -> None:
    conn = _connect()
    conn.execute("CREATE SCHEMA IF NOT EXISTS bronze;")
    # Drop legacy un-prefixed bronze tables (pre source_table rename) so only the
    # <source>_<table> names remain.
    for legacy in list(INCREMENTAL) + list(FULL):
        conn.execute(f"DROP TABLE IF EXISTS bronze.{legacy};")

    # ── incremental tables: current state = latest row per primary key ─────────
    # Bronze tables are named <source>_<table> and carry an ingestion_date column.
    for table, (source, pk, cursor) in INCREMENTAL.items():
        name = f"{source}_{table}"
        pattern = _glob(source, table)
        if not _has_files(conn, pattern):
            print(f"  [skip] bronze.{name}: no parquet found at {pattern}")
            continue
        conn.execute(
            f"""
            CREATE OR REPLACE TABLE bronze.{name} AS
            SELECT * EXCLUDE (_row_num)
            FROM (
                SELECT *,
                       cast(_loaded_at as date) AS ingestion_date,
                       row_number() OVER (
                           PARTITION BY {pk} ORDER BY {cursor} DESC
                       ) AS _row_num
                FROM read_parquet('{pattern}', union_by_name=true)
            )
            WHERE _row_num = 1;
            """
        )
        n = conn.execute(f"SELECT count(*) FROM bronze.{name}").fetchone()[0]
        print(f"  bronze.{name}: {n} rows (deduped by {pk})")

    # ── full tables: latest snapshot as-is ─────────────────────────────────────
    for table, source in FULL.items():
        name = f"{source}_{table}"
        pattern = _glob(source, table)
        if not _has_files(conn, pattern):
            print(f"  [skip] bronze.{name}: no parquet found at {pattern}")
            continue
        # The lake keeps a new partition per run; for full tables keep only the
        # latest snapshot (highest _loaded_at) so repeated lands don't duplicate.
        conn.execute(
            f"""
            CREATE OR REPLACE TABLE bronze.{name} AS
            SELECT * EXCLUDE (_snap_rank)
            FROM (
                SELECT *,
                       cast(_loaded_at as date) AS ingestion_date,
                       dense_rank() OVER (ORDER BY _loaded_at DESC) AS _snap_rank
                FROM read_parquet('{pattern}', union_by_name=true)
            )
            WHERE _snap_rank = 1;
            """
        )
        n = conn.execute(f"SELECT count(*) FROM bronze.{name}").fetchone()[0]
        print(f"  bronze.{name}: {n} rows (latest snapshot)")

    # ── source systems: dedupe by declared PK, newest land wins ───────────────
    # A restating source (GA4, ad platforms) re-delivers rows it already sent; keeping the
    # newest copy per PK is what makes re-polling safe instead of double-counting.
    for system, table, meta in all_tables():
        # Most source tables already carry their system prefix (ads_daily_stats), so only
        # prefix the ones that don't (promotions -> pricing_promotions). Avoids ads_ads_*.
        name = table if table.startswith(f"{system}_") else f"{system}_{table}"
        pattern = _glob(system, table)
        if not _has_files(conn, pattern):
            print(f"  [skip] bronze.{name}: no parquet found at {pattern}")
            continue

        # Plan-versioned sources are immutable and every version is kept: deduping
        # them by PK would silently collapse the version-to-version diff that the
        # whole plan_version scheme exists to support.
        if meta.get("partition") == "plan_version":
            conn.execute(
                f"""
                CREATE OR REPLACE TABLE bronze.{name} AS
                -- hive_partitioning is OFF on purpose. DuckDB would otherwise
                -- auto-detect `plan_version=` in the path and add a column of
                -- that name beside the `_plan_version` already in the data. Two
                -- columns holding the same thing is not merely untidy: it
                -- differs by construction between versions, so every
                -- cross-version row comparison reports 100% divergence.
                SELECT * FROM read_parquet('{pattern}', union_by_name = true,
                                           hive_partitioning = false);
                """
            )
            n = conn.execute(f"SELECT count(*) FROM bronze.{name}").fetchone()[0]
            v = conn.execute(
                f"SELECT count(DISTINCT _plan_version) FROM bronze.{name}").fetchone()[0]
            print(f"  bronze.{name}: {n} rows ({v} plan version(s))")
            continue

        pk = ", ".join(meta["pk"])
        conn.execute(
            f"""
            CREATE OR REPLACE TABLE bronze.{name} AS
            SELECT * EXCLUDE (_row_num)
            FROM (
                SELECT *,
                       cast(_loaded_at as date) AS ingestion_date,
                       row_number() OVER (
                           PARTITION BY {pk} ORDER BY _loaded_at DESC
                       ) AS _row_num
                FROM read_parquet('{pattern}', union_by_name=true)
            )
            WHERE _row_num = 1;
            """
        )
        n = conn.execute(f"SELECT count(*) FROM bronze.{name}").fetchone()[0]
        print(f"  bronze.{name}: {n} rows (deduped by {pk})")

    # ── retire superseded legacy drop tables ──────────────────────────────────
    for legacy in LEGACY_DROP_TABLES:
        conn.execute(f"DROP TABLE IF EXISTS bronze.{legacy};")

    conn.close()
    print("Done — bronze schema loaded from MinIO lake.")


if __name__ == "__main__":
    try:
        load()
    except duckdb.Error as exc:
        print(f"ERROR loading warehouse: {exc}", file=sys.stderr)
        sys.exit(1)
