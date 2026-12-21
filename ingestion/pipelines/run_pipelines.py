"""
Stage 1 — Extract & Land  (MySQL + mock API -> MinIO bronze, Parquet).

Direct columnar lander: read each source table, write Parquet straight to the
MinIO bronze lake. Called by `make land`.

Why not dlt here? dlt's row-by-row normalize + incremental dedup thrashes on the
synthetic data, where ~35k rows share a single `updated_at` value (the loader
used DEFAULT CURRENT_TIMESTAMP in batches). A direct pyarrow write is fast,
transparent, and produces the same lake layout. The lake stays append-only and
load_to_warehouse.py reconstructs current state by primary key.

Lake layout (one new partition per run):
    s3://<BRONZE_BUCKET>/<source>/<table>/date=YYYY-MM-DD/run=YYYY-MM-DDTHHmm/part-0.parquet

Incremental tables pull only rows with cursor > last watermark; watermarks are
persisted as JSON in the `dlt-state` bucket.
"""

import io
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from minio import Minio
from minio.error import S3Error
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # put ingestion/ on sys.path
from drop import DATASETS, get_drop_source

# ── Config ──────────────────────────────────────────────────────────────────────
MYSQL_URL = (
    f"mysql+mysqlconnector://{os.getenv('MYSQL_USER', 'admin')}:"
    f"{os.getenv('MYSQL_PASSWORD', 'admin')}@"
    f"{os.getenv('MYSQL_HOST', 'localhost')}:"
    f"{os.getenv('MYSQL_PORT', '3306')}/"
    f"{os.getenv('MYSQL_DATABASE', 'retail')}"
)
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS   = os.getenv("MINIO_ROOT_USER", "minioadmin")
MINIO_SECRET   = os.getenv("MINIO_ROOT_PASSWORD", "minioadmin")
BRONZE_BUCKET  = os.getenv("BRONZE_BUCKET", "bronze")
STATE_BUCKET   = "dlt-state"

# table -> (cursor column) for incremental MySQL tables; others are full snapshots
# Only `orders` is landed incrementally: it is large, append-heavy, and carries a real
# `updated_at` that moves when a row is mutated.
#
# customers/products/sellers were incremental on `created_at`, which is wrong twice over:
# an EDIT to an existing row never re-lands (a corrected product category would never reach
# the warehouse), and on a day with no new rows nothing lands at all, so `_loaded_at` never
# advances and dbt source freshness reports the table stale. They are small — 33k products,
# 3k sellers, 200k customers — so a full snapshot per run is cheap and correct.
MYSQL_INCREMENTAL = {"orders": "updated_at"}
MYSQL_FULL = ["customers", "products", "sellers", "order_items", "order_payments",
              "order_reviews", "geolocation", "product_category_name_translation"]

_minio = Minio(MINIO_ENDPOINT, access_key=MINIO_ACCESS, secret_key=MINIO_SECRET, secure=False)
_RUN = datetime.now(UTC)
# Partition key is `ingested_on`, NOT `date`: DuckDB's Hive partition inference makes the
# partition value win over a same-named source column, which silently collapsed every
# campaign-spend business date onto the ingestion date. Never name a partition after a
# field a source might also carry.
_PARTITION = f"ingested_on={_RUN.strftime('%Y-%m-%d')}/run={_RUN.strftime('%Y-%m-%dT%H%M')}"


# ── Watermark state (in dlt-state bucket) ────────────────────────────────────────
def _load_watermarks(source: str) -> dict:
    try:
        resp = _minio.get_object(STATE_BUCKET, f"watermarks/{source}.json")
        return json.loads(resp.read())
    except S3Error:
        return {}


def _save_watermarks(source: str, wm: dict) -> None:
    body = json.dumps(wm, default=str).encode()
    _minio.put_object(STATE_BUCKET, f"watermarks/{source}.json",
                      io.BytesIO(body), length=len(body), content_type="application/json")


# ── Write rows -> Parquet -> MinIO ───────────────────────────────────────────────
def _land(source: str, table: str, rows: list[dict], part_name: str = "part-0") -> int:
    if not rows:
        print(f"  [skip] {source}/{table}: 0 new rows")
        return 0
    arrow_table = pa.Table.from_pylist(rows)
    # Stamp every row with the run time so dbt source freshness is meaningful.
    loaded_at = pa.array([_RUN] * arrow_table.num_rows, type=pa.timestamp("us", tz="UTC"))
    arrow_table = arrow_table.append_column("_loaded_at", loaded_at)
    buf = io.BytesIO()
    pq.write_table(arrow_table, buf, compression="zstd")
    buf.seek(0)
    # part_name must be unique per file landed in a run (land_drop lands many).
    key = f"{source}/{table}/{_PARTITION}/{part_name}.parquet"
    _minio.put_object(BRONZE_BUCKET, key, buf, length=buf.getbuffer().nbytes,
                      content_type="application/octet-stream")
    print(f"  landed {source}/{table}: {len(rows)} rows -> {key}")
    return len(rows)


# ── MySQL source ─────────────────────────────────────────────────────────────────
def land_mysql() -> None:
    print("[mysql -> bronze]")
    engine = create_engine(MYSQL_URL)
    wm = _load_watermarks("mysql")
    with engine.connect() as conn:
        for table, cursor in MYSQL_INCREMENTAL.items():
            last = wm.get(table, "1970-01-01 00:00:00")
            rows = [dict(r) for r in conn.execute(
                text(f"SELECT * FROM {table} WHERE {cursor} > :last ORDER BY {cursor}"),
                {"last": last},
            ).mappings()]
            _land("mysql", table, rows)
            if rows:
                wm[table] = str(max(r[cursor] for r in rows))
        for table in MYSQL_FULL:
            rows = [dict(r) for r in conn.execute(text(f"SELECT * FROM {table}")).mappings()]
            _land("mysql", table, rows)
    _save_watermarks("mysql", wm)


# ── Source B: file drop (local dir or Google Drive) ──────────────────────────────
def land_drop() -> None:
    print("[drop -> bronze]")
    drop = get_drop_source()
    wm = _load_watermarks("drop")  # dataset -> [processed filenames]
    for dataset in DATASETS:
        done = set(wm.get(dataset, []))
        for fname in drop.list_files(dataset):
            if fname in done:
                continue
            _header, rows = drop.read_rows(dataset, fname)
            part = "part_" + fname.removesuffix(".csv").replace("=", "_").replace("-", "")
            _land("drop", dataset, rows, part_name=part)
            done.add(fname)
        wm[dataset] = sorted(done)
    _save_watermarks("drop", wm)


def land_source_systems() -> None:
    """Land every CSV under data-sources/<system>/ as bronze/<system>/<table>.

    Uses pyarrow's CSV reader rather than csv.DictReader: these files run to ~900k rows and
    a row-at-a-time Python dict pass is both slow and memory-hungry.
    """
    import pyarrow.csv as pv
    from source_systems import SOURCE_SYSTEMS

    root = Path(__file__).resolve().parents[2] / "data-sources"
    print("[source systems -> bronze]")
    for system, tables in SOURCE_SYSTEMS.items():
        for table in tables:
            path = root / system / f"{table}.csv"
            if not path.exists():
                print(f"  [skip] {system}/{table}: no file at {path}")
                continue
            # All-string read: types are asserted in dbt staging, not guessed at landing,
            # so a stray value can never silently change a column's type between runs.
            tbl = pv.read_csv(
                path,
                convert_options=pv.ConvertOptions(
                    column_types={n: pa.string() for n in
                                  pv.open_csv(path).schema.names}),
            )
            tbl = tbl.append_column(
                "_loaded_at",
                pa.array([_RUN] * tbl.num_rows, type=pa.timestamp("us", tz="UTC")))
            tbl = tbl.append_column(
                "_source_system", pa.array([system] * tbl.num_rows, type=pa.string()))
            buf = io.BytesIO()
            pq.write_table(tbl, buf, compression="zstd")
            buf.seek(0)
            key = f"{system}/{table}/{_PARTITION}/part-0.parquet"
            _minio.put_object(BRONZE_BUCKET, key, buf, length=buf.getbuffer().nbytes,
                              content_type="application/octet-stream")
            print(f"  landed {system}/{table}: {tbl.num_rows:,} rows -> {key}")


def run() -> None:
    land_mysql()
    # NOTE: land_drop() is retired. Every legacy Source-B dataset is superseded by a
    # real-world source system: campaigns/spends/attribution -> ads, stores +
    # inventory_snapshots + store_sales -> wms, product_costs -> erp, promotions -> pricing.
    # Running both would publish two conflicting campaign facts.
    land_source_systems()
    print("Done — landed to MinIO bronze.")


if __name__ == "__main__":
    run()
