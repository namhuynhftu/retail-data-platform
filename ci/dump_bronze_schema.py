"""Regenerate ci/bronze_schema.sql (columns + types, NO rows) from a built warehouse.

    python ci/dump_bronze_schema.py transform/dbt/retail.duckdb
"""
import sys
from pathlib import Path

import duckdb

con = duckdb.connect(sys.argv[1], read_only=True)
rows = con.sql("select table_name, column_name, data_type from information_schema.columns "
               "where table_schema = 'bronze' order by table_name, ordinal_position").fetchall()
tables: dict[str, list[str]] = {}
for table, col, typ in rows:
    tables.setdefault(table, []).append(f'    "{col}" {typ}')
out = ["-- Bronze SCHEMA ONLY (no rows) for CI: `dbt build` runs every model, contract and test",
       "-- against empty sources. Regenerate from a built warehouse with ci/dump_bronze_schema.py",
       "-- whenever a source table's columns change. Carries no data — safe to commit.",
       "create schema if not exists bronze;"]
out += [f"create table bronze.{t} (\n" + ",\n".join(c) + "\n);" for t, c in tables.items()]
Path(__file__).with_name("bronze_schema.sql").write_text("\n".join(out) + "\n")
print(f"{len(tables)} bronze tables -> ci/bronze_schema.sql")
