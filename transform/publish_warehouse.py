"""Publish the built warehouse: atomic swap, then `warehouse.json`.

    python transform/publish_warehouse.py

Moves `transform/dbt/.staging/retail.duckdb` over `transform/dbt/retail.duckdb` (one
`rename`, atomic on one filesystem — a reader never sees a half-built warehouse), then writes
`transform/dbt/warehouse.json` beside it:

    {"path": "retail.duckdb", "built_at": ..., "pipeline_version": ..., "dbt_run_id": ...}

`path` is relative to warehouse.json, so the handoff survives being mounted anywhere
(host, container, another repo's bootstrap). Downstream layers read this file and nothing
else from this repo. Both `make transform` and the Airflow DAG call this script, so there is
one publish path.

pipeline_version comes from PIPELINE_VERSION (the Makefile passes `git describe`), else
"unknown". dbt_run_id is the invocation id of the last dbt build (target/run_results.json).
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

DBT_DIR = Path(__file__).resolve().parent / "dbt"
STAGING = DBT_DIR / ".staging" / "retail.duckdb"
PUBLISHED = DBT_DIR / "retail.duckdb"
HANDOFF = DBT_DIR / "warehouse.json"


def _dbt_run_id() -> str | None:
    try:
        rr = json.loads((DBT_DIR / "target" / "run_results.json").read_text())
        return rr["metadata"]["invocation_id"]
    except (OSError, KeyError, ValueError):
        return None


def main() -> None:
    if not STAGING.exists():
        raise SystemExit(f"nothing to publish: {STAGING} does not exist (run dbt build first)")
    STAGING.replace(PUBLISHED)  # atomic swap
    handoff = {
        "path": PUBLISHED.name,
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pipeline_version": os.environ.get("PIPELINE_VERSION") or "unknown",
        "dbt_run_id": _dbt_run_id(),
    }
    tmp = HANDOFF.with_suffix(".tmp")
    tmp.write_text(json.dumps(handoff, indent=1) + "\n")
    tmp.replace(HANDOFF)
    print(f"✅ Published {PUBLISHED} (atomic swap) · warehouse.json {handoff['pipeline_version']}")


if __name__ == "__main__":
    main()
