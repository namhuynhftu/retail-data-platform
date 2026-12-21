SHELL := /bin/bash

# ─────────────────────────────────────────────────────────────────────────────
# The WHOLE project runs through this Makefile. Every data step execs into the
# running Docker stack: the Airflow container image already bundles every
# runtime dependency (minio, pyarrow, duckdb, mysql-connector, dbt) and reaches
# mysql / minio / mock-api by their compose service names. So a newcomer needs
# only Docker + make — no host Python setup.
#
#   ❗ FIRST RUN ORDER (or just run `make all`):
#        make up         → start pipeline services + create MinIO buckets
#        make fetch-data → STEP 1: download the demo dataset (or `make bootstrap`
#                          to generate it — bootstrap is fully self-contained)
#        make load       → STEP 2: SEED MYSQL from data-sources/raw   ← REQUIRED
#        make sources    → STEP 3: generate the 10 other source systems ← REQUIRED
#        make ingest     → STEP 4: land every system to the lake + load the warehouse
#        make transform  → STEP 5: dbt build (bronze → silver → gold) + atomic publish
#                          + warehouse.json (the handoff downstream readers use)
#
#   Guards: `make ingest` refuses until MySQL is seeded AND the source systems exist.
#   Every generated CSV is gitignored build output — nothing to download by hand.
#   This repo ends at a published, contracted warehouse that a semantic layer or BI tool
#   reads through warehouse.json.
# ─────────────────────────────────────────────────────────────────────────────

EXEC    := docker compose exec -T airflow-scheduler
STAGING := transform/dbt/.staging/retail.duckdb
MYSQL   := docker compose exec -T mysql mysql -uadmin -padmin retail -N
PROJECT := /opt/airflow/project
# Stamped into warehouse.json so downstream layers can tell which pipeline built the data.
PIPELINE_VERSION ?= $(shell git describe --tags --always --dirty 2>/dev/null || echo unknown)

.DEFAULT_GOAL := help
.PHONY: help all up down fetch-data bootstrap load \
        sources sources-force require-sources ingest land load-warehouse stage \
        transform test tick require-data ps logs clean \
        setup lint build release check-boundaries

help:  ## Show this help
	@echo "retail-data-platform — ingestion + transformation, run through make."
	@echo ""
	@echo "Quick start (fresh machine):  make all"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
	  | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-16s\033[0m %s\n",$$1,$$2}'

# ── Full run ─────────────────────────────────────────────────────────────────
all: up fetch-data load sources ingest transform  ## Run the ENTIRE project end to end (start here)
	@echo ""
	@echo "✅ Done. Warehouse published: transform/dbt/retail.duckdb + transform/dbt/warehouse.json"
	@echo "   Airflow UI:    http://localhost:8082"
	@echo "   MinIO console: http://localhost:9001  (minioadmin / minioadmin)"

# ── Infrastructure ───────────────────────────────────────────────────────────
up:  ## Start pipeline services (Docker) + create MinIO buckets
	docker compose up -d --build
	@echo "Waiting for MySQL to be ready..."
	@until docker compose exec -T mysql mysqladmin ping -h localhost -uadmin -padmin --silent >/dev/null 2>&1; do sleep 2; done
	@echo "Waiting for the Airflow runtime to be ready..."
	@until docker compose exec -T airflow-scheduler true >/dev/null 2>&1; do sleep 2; done
	@echo "Creating MinIO buckets (bronze / silver / gold / dlt-state)..."
	$(EXEC) python $(PROJECT)/infra/minio_setup.py

down:  ## Stop all services (data volumes are kept)
	docker compose down

# ── STEP 1 — seed the operational DB (run this BEFORE ingest) ────────────────
fetch-data:  ## STEP 1 (new machine): download the demo dataset (raw + drop) from Google Drive
	@if $(EXEC) test -f $(PROJECT)/data-sources/raw/olist_orders_dataset.csv 2>/dev/null; then \
	  echo "data-sources/raw already present — skipping download. (rm it to force re-fetch.)"; \
	else \
	  $(EXEC) python $(PROJECT)/data-sources/fetch_data.py; \
	fi

bootstrap:  ## (creator) generate fresh ~5y synthetic data into raw/ + drop (instead of fetch-data)
	$(EXEC) python $(PROJECT)/data-sources/generate.py --mode bootstrap

load:  ## STEP 2: load data-sources/raw CSVs → MySQL (run fetch-data or bootstrap first)
	@rows=$$($(MYSQL) -e 'SELECT COUNT(*) FROM orders' 2>/dev/null | tr -d '\r'); \
	if [ "$${rows:-0}" -gt 0 ] 2>/dev/null; then \
	  echo "MySQL already seeded ($$rows orders) — skipping. (\`make clean\` for a full reset.)"; \
	elif ! $(EXEC) test -f $(PROJECT)/data-sources/raw/olist_orders_dataset.csv 2>/dev/null; then \
	  echo "❌ No data in data-sources/raw/. Run \`make fetch-data\` (download) or \`make bootstrap\` (generate) first."; \
	  exit 1; \
	else \
	  echo "Loading data-sources/raw CSVs into MySQL..."; \
	  $(EXEC) python $(PROJECT)/data-sources/mysql/loader.py; \
	fi

# ── STEP 3 — generate the non-MySQL source systems ───────────────────────────
sources: require-data  ## STEP 3: generate CRM/GA4/ads/ecom/ERP/WMS/support/pricing/market/config
	@# The source CSVs are BUILD OUTPUT, not source code — they are gitignored and
	@# regenerated here, deterministically, from one seeded world read out of MySQL. A fresh
	@# clone therefore produces a complete, self-consistent multi-source platform with no
	@# manual download step. Skips if the systems are already present.
	@if $(EXEC) test -f $(PROJECT)/data-sources/ads/ads_daily_stats.csv 2>/dev/null; then \
	  echo "Source systems already generated — skipping. (\`make sources-force\` to rebuild.)"; \
	else \
	  $(EXEC) python $(PROJECT)/data-sources/generate_sources.py; \
	fi

sources-force:  ## Regenerate every source system from scratch (same seed => same data)
	$(EXEC) python $(PROJECT)/data-sources/generate_sources.py

# ── STEP 4 — ingest into the lake + warehouse ────────────────────────────────
ingest: require-sources land load-warehouse  ## STEP 4: land to MinIO + load DuckDB

require-sources:
	@if ! $(EXEC) test -f $(PROJECT)/data-sources/ads/ads_daily_stats.csv 2>/dev/null; then \
	  echo ""; \
	  echo "❌ Source systems have not been generated — the lake would only get MySQL."; \
	  echo "   Run:   make sources        (or just: make all)"; \
	  echo ""; \
	  exit 1; \
	fi

land: require-data  ## Stage 1: MySQL + API → MinIO bronze (parquet)
	@echo "Stage 1 — landing MySQL + API into MinIO bronze (parquet)..."
	$(EXEC) bash -c "cd $(PROJECT)/ingestion && python pipelines/run_pipelines.py"

load-warehouse: stage  ## Stage 2: MinIO bronze → DuckDB bronze schema (into the staging warehouse)
	@echo "Stage 2 — loading MinIO bronze parquet into DuckDB bronze schema..."
	$(EXEC) bash -c "DUCKDB_PATH=$(PROJECT)/$(STAGING) python $(PROJECT)/ingestion/load_to_warehouse.py"

stage:  ## (internal) ensure the staging warehouse exists, seeded from the published one
	@# Bronze lives inside the warehouse file, so staging must start from the published copy —
	@# a fresh empty file would leave dbt with no `bronze` schema to read.
	@# Also drops silver/gold: dbt never drops the relation of a model you DELETE, so a
	@# removed mart would linger and the serving layer would query the stale copy. Done here
	@# rather than in an on-run-start hook so dbt builds its relation cache after the drop.
	$(EXEC) bash -c "cd $(PROJECT)/transform/dbt && mkdir -p .staging \
	  && { [ -f .staging/retail.duckdb ] || { [ -f retail.duckdb ] && cp retail.duckdb .staging/retail.duckdb; } ; } ; \
	  python -c \"import duckdb,os,sys; p='.staging/retail.duckdb'; \
	c=duckdb.connect(p) if os.path.exists(p) else sys.exit(0); \
	c.execute('drop schema if exists silver cascade'); \
	c.execute('drop schema if exists gold cascade'); c.close()\" ; true"

# ── STEP 5 — transform ───────────────────────────────────────────────────────
transform: stage  ## STEP 5: dbt build + tests, published atomically
	@echo "Running dbt build (bronze → silver → gold)..."
	@# Blue/green: build into .staging/, then atomically mv it over the served file. dbt cannot
	@# write the file a reader holds open, and a half-built warehouse must
	@# never be readable. mv is atomic within the same filesystem.
	@# Keep the same FILENAME: DuckDB derives the catalog name from the file stem and silver
	@# views embed it, so building as retail.build.duckdb then renaming would break them.
	@#
	@# transform/publish_warehouse.py does the swap and writes warehouse.json — the handoff
	@# downstream repos read (path, built_at, pipeline version, dbt run id).
	@# --project-dir . is not decoration. dbt 1.12 resolves a default --project-dir
	@# that does not survive being run from inside the project directory here, so
	@# every invocation states it. It is correct on older dbt too.
	$(EXEC) bash -c "cd $(PROJECT)/transform/dbt \
	  && DUCKDB_PATH=.staging/retail.duckdb /opt/dbt-venv/bin/dbt build --project-dir . --profiles-dir ../duckdb \
	  && PIPELINE_VERSION=$(PIPELINE_VERSION) python $(PROJECT)/transform/publish_warehouse.py"

test:  ## Run dbt tests only
	$(EXEC) bash -c "cd $(PROJECT)/transform/dbt && /opt/dbt-venv/bin/dbt test --project-dir . --profiles-dir ../duckdb"

tick:  ## Simulate one new day: generate +1 day (MySQL + drop) → ingest → transform
	$(EXEC) python $(PROJECT)/data-sources/generate.py --mode daily --days 1
	$(MAKE) ingest
	$(MAKE) transform

# ── Guard: fail early with a clear message if MySQL was never seeded ─────────
require-data:
	@rows=$$($(MYSQL) -e 'SELECT COUNT(*) FROM orders' 2>/dev/null | tr -d '\r'); \
	if [ -z "$$rows" ] || [ "$$rows" = "0" ]; then \
	  echo ""; \
	  echo "❌ MySQL 'retail' is empty — the pipeline has no source data."; \
	  echo "   Run STEP 1 first:   make load"; \
	  echo "   (or just run the whole thing in order:   make all)"; \
	  echo ""; \
	  exit 1; \
	fi

# ── Utilities ────────────────────────────────────────────────────────────────
ps:  ## Show container status
	docker compose ps

logs:  ## Tail logs for all services
	docker compose logs -f

clean:  ## Stop services AND delete all data volumes (full reset)
	docker compose down -v

# ── Repo standards ──────────────────────────────────────────────────
setup:  ## Host dev env: uv venv with ruff + dbt (the pipeline itself runs in Docker)
	uv sync

lint:  ## ruff (Python) + sqlfluff parse (dbt SQL)
	uv run ruff check .
	@for d in transform/dbt/models transform/dbt/tests; do \
	  uv run sqlfluff parse $$d >/dev/null || { echo "sqlfluff: unparsable SQL under $$d"; exit 1; }; done

build: transform  ## Alias: build and publish the warehouse

check-boundaries:  ## Fail on a path reference or import into another omega repo
	bash .github/check_boundaries.sh

release:  ## Tag a release: make release VERSION=v1.2.3 (CI builds the release notes)
	@test -n "$(VERSION)" || { echo "usage: make release VERSION=v1.2.3"; exit 1; }
	git tag -a $(VERSION) -m "retail-data-platform $(VERSION)" && git push origin $(VERSION)
