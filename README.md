# retail-data-platform

An end-to-end analytics platform for an e-commerce retailer. Twelve source systems land in an
S3-compatible lake (MinIO). They are loaded into a DuckDB warehouse and modeled with dbt from
bronze to silver to **contracted gold**. Airflow 3 orchestrates the run, and the warehouse is
published only after every test passes.

```bash
make all     # needs Docker + make. Starts the stack, seeds data, ingests, builds, publishes.
```

## What to look at

| If you care about | Look at |
|---|---|
| Data modeling | 76 dbt models: 42 staging (silver), 33 marts (gold) across 10 business domains, in [`transform/dbt/models`](transform/dbt/models) |
| Data contracts | 14 gold models with **enforced dbt model contracts**: column names, types, `not_null` / `unique` keys, in [`_contracts.yml`](transform/dbt/models/marts/_contracts.yml). A rename or type change fails the build, not the dashboard. |
| Testing | 233 dbt nodes pass in CI: models, generic tests, 11 singular tests and contracts, run against a schema-only bronze fixture |
| Safe publishing | Blue/green build: dbt builds into a staging file, then [`publish_warehouse.py`](transform/publish_warehouse.py) swaps it in atomically and writes `warehouse.json` (path, built time, version, dbt run id) |
| Orchestration | Airflow 3 DAG [`retail_pipeline`](orchestration/dags/retail_pipeline.py): validate → generate → land → stage → load → **source freshness gate** → dbt build → publish |
| Ingestion design | A source registry ([`source_systems.py`](ingestion/source_systems.py)) declares grain, primary key and restatement window per table; the loader dedupes on it |
| Realistic test data | Deterministic, seeded generators ([`data-sources/generators`](data-sources/generators)) derive every system from the same orders, so CRM, ads, GA4, WMS and pricing agree with each other |
| Engineering practice | GitHub Actions: ruff, sqlfluff, a repo boundary check, full dbt build; tagged releases with notes from Conventional Commits |

## Architecture

```mermaid
flowchart LR
  subgraph Sources
    MY[(MySQL<br/>orders, items,<br/>customers, sellers)]
    GEN[Generated systems<br/>CRM · GA4 · Ads · E-com<br/>ERP · WMS · Support<br/>Pricing · Market · Config]
    DRV[File drop<br/>local or Google Drive]
  end
  subgraph Lake["MinIO lake (bronze)"]
    PQ[Parquet<br/>system/table/ingested_on=/run=]
  end
  subgraph WH["DuckDB warehouse"]
    BR[bronze] --> SI[silver<br/>dbt staging] --> GO[gold<br/>contracted marts]
  end
  MY --> PQ
  GEN --> PQ
  DRV --> PQ
  PQ --> BR
  GO --> PUB[atomic publish<br/>+ warehouse.json]
```

The lake partition key is `ingested_on`, never a business date: a partition named after a
business field lets Hive partition inference silently overwrite that field.

## Gold marts by domain

| Domain | Examples |
|---|---|
| Core | `fact_orders`, `fact_order_items`, `dim_customer`, `dim_product`, `dim_seller`, `bridge_customer_identity` |
| Customer | RFM segments, target lists |
| Marketing | campaign daily performance, GA4 funnel, order-to-campaign attribution |
| Pricing | price history, promotion lift, price elasticity that reports its r² and declines to give a number when the fit is too weak |
| Supply | demand forecast, forecast accuracy, inventory snapshot, reorder recommendations |
| Fulfillment | order fulfillment, late-delivery risk |
| Merchandising | ABC × XYZ assortment classification, product daily |
| Geography | performance and opportunity scoring by state |
| Marketplace | seller scorecard |
| Automation | daily metrics, anomaly events, recommended actions, weekly review |

## Run it

| Target | What it does |
|---|---|
| `make all` | Full run, start here |
| `make up` / `make down` | Start or stop Docker services (MySQL, MinIO, Airflow) |
| `make fetch-data` or `make bootstrap` | Download the demo dataset, or generate ~5 years of synthetic data from scratch |
| `make load` → `make sources` → `make ingest` → `make transform` | The same steps, one at a time |
| `make tick` | Simulate one new day of data end to end |
| `make test` | dbt tests only |
| `make lint` | ruff + sqlfluff |

Airflow UI: `localhost:8082`. MinIO console: `localhost:9001` (`minioadmin` / `minioadmin`, local only).

The CI build, without Docker:

```bash
uv sync
export DUCKDB_PATH=$PWD/ci/retail.duckdb
uv run python -c "import duckdb,os; duckdb.connect(os.environ['DUCKDB_PATH']).execute(open('ci/bronze_schema.sql').read())"
cd transform/dbt && uv run dbt build --project-dir . --profiles-dir ../duckdb
```

## Stack

dbt-core + dbt-duckdb · DuckDB 1.5 (pinned) · Airflow 3 · MinIO · MySQL 8 · Python 3.11
(PyArrow, SQLAlchemy) · Docker Compose · GitHub Actions · uv · ruff · sqlfluff

DuckDB is pinned (`==1.5.3`) in the image and in `pyproject.toml`. An unpinned rebuild once
pulled DuckDB 2.0, whose decimal widening broke the gold contracts.

## Data

All data is synthetic. The operational tables follow the schema of the public
[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
`make bootstrap` synthesizes about 5 years of orders from scratch with no download, and
`make fetch-data` downloads a prebuilt demo copy instead. Every other source system is
generated deterministically from those orders (seed `OMEGA_SEED`). Generated CSVs are build
output and never committed. Secrets live only in `.env` (copy `.env.example`) or `secrets/`, both gitignored.
