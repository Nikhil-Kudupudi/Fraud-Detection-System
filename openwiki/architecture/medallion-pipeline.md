---
type: architecture
title: Medallion pipeline architecture
description: End-to-end flow of the PaySim fraud pipeline from CSV through bronze, silver and gold Parquet layers in DuckDB to the Streamlit dashboard, and the design rules that hold it together.
tags: [architecture, pipeline, duckdb, medallion]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-04T00:46:34.230Z
sources:
  - id: openwiki-source-2c150224c03b91cd2e1fdd33
    resource: repo://docs/backlog.md
  - id: openwiki-source-73669d088e1f444410c0bab4
    resource: repo://pipeline/bronze.py
  - id: openwiki-source-cf5b27831ea3f65a3e47d408
    resource: repo://pipeline/gold.py
  - id: openwiki-source-7e4b0c1b509bf7368ab35ea7
    resource: repo://pipeline/run_all.py
  - id: openwiki-source-f30f38e2dd9bc528a4218ad2
    resource: repo://pipeline/silver.py
generated: { by: "claude-code", at: "2026-12-04T00:46:34.230Z" }
---

# Medallion pipeline architecture

The repository is a batch, full-rebuild medallion pipeline over the PaySim synthetic mobile-money log. Every stage is a plain Python module that issues SQL to DuckDB's in-process default connection (`duckdb.sql(...)`) and hands its result to the next stage through Parquet files under `lake/`.

## Flow

```
paysim_data/dataset.csv
   │ pipeline/bronze.py   run_bronze_data()      -> lake/bronze/transactions/  (hive: ingested_at_source, type, isFraud)
   │ pipeline/silver.py   run_silver_pipeline()  -> lake/silver/transactions/  (hive: sim_day)
   │ pipeline/gold.py     run_gold_pipeline()    -> lake/gold/<table>.parquet  (one file per gold table)
   ▼ dashboard/app.py     Streamlit, reads lake/gold only
```

`pipeline/run_all.py` is the orchestrator: `run_all()` calls bronze, silver and gold in order and prints a banner per stage. There is no scheduler, retry or partial-run logic; an exception in any stage (including a failed assert check) stops the run.

## Stage boundaries are files, not tables

Each stage reads the previous stage's Parquet output rather than relying on the in-memory table left behind:

- silver reads `lake/bronze/transactions/` with `hive_partitioning=true`, so the bronze partition keys come back as columns;
- gold first runs `load_silver_transactions()`, which recreates `silver_transactions` from `lake/silver/transactions/*/*.parquet`.

Because of this, `python -m pipeline.gold` can be rerun on its own against an existing silver lake, and the same holds for silver against bronze. The in-memory DuckDB database is discarded when the process exits; nothing persists in a `.duckdb` file (those are git-ignored anyway).

## Design rules

- **Rebuild, don't patch.** Every table is a single `CREATE OR REPLACE TABLE ... AS SELECT`, and the bronze/silver `COPY` uses `OVERWRITE`, so reruns are idempotent.
- **Flag, never drop.** Silver keeps every bronze row and marks problems with `dq_*` / `*_error` booleans; see [Silver transactions](../pipeline/silver.md).
- **Reconcile every layer.** Silver asserts its row and fraud counts; gold asserts its totals match silver. See [Layer checks](../testing/layer-checks.md).
- **Dashboard reads gold only.** See [Streamlit dashboard](../dashboard/streamlit-dashboard.md).

## Where the code diverges from `docs/backlog.md`

The backlog's layer contracts are the target, not a description of current code:

- Bronze lineage column is `ingested_at_source` (a `YYYY-MM-DD` string), not `_ingested_at`.
- Silver uses `drains_origin`, `orig_balance_error`, `dest_balance_error`, `dq_orig_balance_mismatch` rather than the contract's `drains_sender_balance` / `sender_*` names, and has no `is_cap_amount` or `is_post_day17` column (gold computes `is_post_day17` itself).
- There is no `silver.dq_results` table and no `tests/` directory; checks are asserts inside the stage modules.
- `gold_rule_performance` scores only the `isFlaggedFraud` rule (marked `shortcut:` in code).

## Related

- [Bronze ingestion](../pipeline/bronze.md) · [Silver transactions](../pipeline/silver.md) · [Gold aggregates](../pipeline/gold.md)
- [PaySim dataset and caveats](../concepts/paysim-data.md)
