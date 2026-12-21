"""
Retail medallion pipeline (Airflow 3.0).

    validate_connections
      -> generate_operational_delta      (+1 day of orders in MySQL)
      -> generate_source_systems         (CRM/GA4/ads/ecom/ERP/WMS/support/pricing/market)
      -> land_to_lake                    (all systems -> MinIO bronze, ingested_on= partitions)
      -> stage_warehouse                 (seed staging file, drop silver/gold)
      -> load_warehouse                  (lake -> DuckDB bronze, into the STAGING file)
      -> dbt_source_freshness            (gate: refuse to publish stale sources)
      -> dbt_build                       (silver -> gold, in staging)
      -> publish_warehouse               (atomic swap into the served file + warehouse.json)

Two things this DAG does that the previous version did not:

  1. It builds into a STAGING warehouse and only swaps it into place at the end. dbt cannot
     write the file the serving container holds open, and readers must never see a
     half-built warehouse.
  2. It gates. Source freshness and the dbt build (tests + enforced model contracts) run
     before the swap, so a broken build fails loudly instead of quietly publishing.
     Semantic validation and golden evals run in the downstream repos' CI.

Tasks run inside the Airflow image (orchestration/Dockerfile). The repo is mounted at
/opt/airflow/project; MySQL/MinIO are reached via their compose service names.
"""

from datetime import datetime

from airflow.sdk import DAG
from airflow.providers.standard.operators.bash import BashOperator

PROJECT = "/opt/airflow/project"
DBT_DIR = f"{PROJECT}/transform/dbt"
PROFILES = f"{PROJECT}/transform/duckdb"
STAGING = ".staging/retail.duckdb"
PUBLISHED = f"{DBT_DIR}/retail.duckdb"
DBT = "/opt/dbt-venv/bin/dbt"

with DAG(
    dag_id="retail_pipeline",
    description="generate -> land -> load -> freshness -> dbt -> publish",
    start_date=datetime(2024, 1, 1),
    schedule="0 6 * * *",   # daily 06:00
    catchup=False,
    tags=["retail", "medallion"],
) as dag:

    validate_connections = BashOperator(
        task_id="validate_connections",
        bash_command=f"python {PROJECT}/orchestration/validate_connections.py",
    )

    # Append the next day of orders to MySQL. No-op if MySQL is empty
    # (bootstrap with `make load` first).
    generate_operational_delta = BashOperator(
        task_id="generate_operational_delta",
        bash_command=f"python {PROJECT}/data-sources/generate.py --mode daily --days 1",
    )

    # Regenerate the derived source systems so they stay consistent with the new orders.
    # --skip-reviews: review repair is a one-time backfill, not a daily operation.
    generate_source_systems = BashOperator(
        task_id="generate_source_systems",
        bash_command=f"python {PROJECT}/data-sources/generate_sources.py --skip-reviews",
    )

    land_to_lake = BashOperator(
        task_id="land_to_lake",
        bash_command=f"cd {PROJECT}/ingestion && python pipelines/run_pipelines.py",
    )

    # Seed the staging warehouse from the published one (bronze lives inside the file), then
    # drop silver/gold. dbt never drops the relation of a model you DELETE, so without this a
    # removed mart lingers and serving queries the stale copy.
    stage_warehouse = BashOperator(
        task_id="stage_warehouse",
        bash_command=(
            f"cd {DBT_DIR} && mkdir -p .staging && "
            f"{{ [ -f {STAGING} ] || cp retail.duckdb {STAGING}; }} ; "
            f"python -c \"import duckdb; c=duckdb.connect('{STAGING}'); "
            f"c.execute('drop schema if exists silver cascade'); "
            f"c.execute('drop schema if exists gold cascade'); c.close()\""
        ),
    )

    load_warehouse = BashOperator(
        task_id="load_warehouse",
        bash_command=(
            f"cd {DBT_DIR} && DUCKDB_PATH={DBT_DIR}/{STAGING} "
            f"python {PROJECT}/ingestion/load_to_warehouse.py"
        ),
    )

    # Freshness is its own command — `dbt build` does NOT run it. The README used to claim
    # otherwise while all 17 sources sat stale.
    dbt_source_freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=(
            f"cd {DBT_DIR} && DUCKDB_PATH={STAGING} "
            f"{DBT} source freshness --project-dir . --profiles-dir {PROFILES}"
        ),
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=(
            f"cd {DBT_DIR} && DUCKDB_PATH={STAGING} "
            f"{DBT} build --project-dir . --profiles-dir {PROFILES}"
        ),
    )

    # One publish path for make and the DAG: atomic swap, then warehouse.json (the handoff
    # downstream layers read). This DAG ends at a published, contracted warehouse.
    publish_warehouse = BashOperator(
        task_id="publish_warehouse",
        bash_command=f"python {PROJECT}/transform/publish_warehouse.py",
    )

    (
        validate_connections
        >> generate_operational_delta
        >> generate_source_systems
        >> land_to_lake
        >> stage_warehouse
        >> load_warehouse
        >> dbt_source_freshness
        >> dbt_build
        >> publish_warehouse
    )
