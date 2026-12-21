# Airflow 3.0 image for the retail platform orchestrator.
# Bundles the lightweight pipeline runtime deps so the DAG's tasks can run
# ingestion in-container. dbt lives in an isolated venv to avoid dependency
# conflicts with Airflow.
FROM apache/airflow:3.0.3

# Ingestion/runtime deps (coexist with Airflow's pins; sqlalchemy/requests/pyyaml
# are already provided by the Airflow image, so we don't re-pin them here).
RUN pip install --no-cache-dir \
    "pyarrow>=16.0.0" \
    "minio>=7.2.0" \
    "mysql-connector-python>=8.4.0" \
    "duckdb==1.5.3" \
    "google-api-python-client>=2.0.0" \
    "google-auth>=2.0.0" \
    "gdown>=5.0.0" \
    "openpyxl>=3.1"
# dbt in its own venv (kept off Airflow's dependency graph). The dbt_build task
# calls /opt/dbt-venv/bin/dbt.
USER root
# duckdb is PINNED to the version downstream readers open the warehouse with:
# the warehouse file is written here and read there, and an unpinned rebuild once pulled
# duckdb 2.0 — new decimal widening broke the gold contracts, and a newer storage format
# can be unreadable by an older reader. Bump all three together, deliberately.
RUN python -m venv /opt/dbt-venv \
    && /opt/dbt-venv/bin/pip install --no-cache-dir "dbt-duckdb>=1.8.0" "duckdb==1.5.3" \
    && chown -R airflow /opt/dbt-venv
USER airflow
