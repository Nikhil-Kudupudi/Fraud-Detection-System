---
type: pipeline-stage
title: Bronze ingestion
description: How pipeline/bronze.py lands the PaySim CSV unchanged into a hive-partitioned Parquet bronze layer with lineage columns, and what downstream stages inherit from that layout.
tags: [pipeline, bronze, ingestion, parquet]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-04T00:46:34.230Z
sources:
  - id: openwiki-source-73669d088e1f444410c0bab4
    resource: repo://pipeline/bronze.py
generated: { by: "claude-code", at: "2026-12-04T00:46:34.230Z" }
---

# Bronze ingestion

`pipeline/bronze.py` exposes one function, `run_bronze_data()`. It is the first stage called by `run_all()`.

## What it does

1. `CREATE OR REPLACE TABLE fraud_data AS SELECT * , ... FROM read_csv('./paysim_data/dataset.csv')` keeps all 11 source columns with their values unchanged and adds three lineage columns:
   - `_row_num` — `row_number() OVER ()`, later the silver `txn_id`;
   - `_source_file` — the constant `'dataset.csv'`;
   - `ingested_at_source` — today's date as a `YYYY-MM-DD` string.
2. `COPY fraud_data TO 'lake/bronze/transactions' (FORMAT PARQUET, PARTITION_BY (ingested_at_source, type, isFraud), OVERWRITE)` writes a hive-partitioned directory tree, replacing any previous bronze output.
3. Returns `[(total_records, ingested_at_source, actual_rows)]`, comparing the loaded count with a second `count(*)` over the CSV. This is returned and printed when run as `__main__`, but **not asserted**; the hard row-count check happens in silver.

## Layout consequences

- Partition columns (`ingested_at_source`, `type`, `isFraud`) are stored as directory names, not inside the files. Silver must read with `hive_partitioning=true` to get them back, and their types are then inferred from the path strings.
- `OVERWRITE` wipes the whole tree, so only one `ingested_at_source` value exists at a time; there is no append or history yet (incremental loads are roadmap item E8).
- CSV column types come from DuckDB's `read_csv` auto-detection; bronze does no casting.
- `row_number() OVER ()` has no `ORDER BY`, so `_row_num` follows DuckDB's scan order and is not formally guaranteed to be identical across runs.

## Related

- [Silver transactions](silver.md) · [PaySim dataset and caveats](../concepts/paysim-data.md) · [Medallion pipeline architecture](../architecture/medallion-pipeline.md)
