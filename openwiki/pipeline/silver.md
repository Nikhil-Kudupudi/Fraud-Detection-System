---
type: pipeline-stage
title: Silver transactions
description: How pipeline/silver.py renames, types and enriches every bronze row into silver_transactions with time, business and data-quality flag columns, checks it, and writes it partitioned by sim_day; plus where it diverges from the backlog contract.
tags: [pipeline, silver, data-quality, enrichment]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-04T00:46:34.230Z
sources:
  - id: openwiki-source-2c150224c03b91cd2e1fdd33
    resource: repo://docs/backlog.md
  - id: openwiki-source-f30f38e2dd9bc528a4218ad2
    resource: repo://pipeline/silver.py
generated: { by: "claude-code", at: "2026-12-04T00:46:34.230Z" }
---

# Silver transactions

`pipeline/silver.py` builds one clean row per transaction. Entry point `run_silver_pipeline()` runs `build_silver_transactions()`, then `test_silver_transactions()`, then `COPY silver_transactions TO 'lake/silver/transactions' (FORMAT PARQUET, PARTITION_BY (sim_day), OVERWRITE)`. Because the tests run before the `COPY`, a failed check leaves the previous silver output untouched.

The header comments (T2.1–T2.6) are the task list from `docs/backlog.md`; the SQL below them is what actually runs.

## Input

`read_parquet('lake/bronze/transactions/', hive_partitioning=true)` — the bronze partition keys `ingested_at_source`, `type` and `isFraud` come back as columns from directory names.

## Columns

**Renamed and typed**

| Silver | Source | Type |
|---|---|---|
| `txn_id` | `_row_num` | integer |
| `amount` | `amount` | `DECIMAL(18,2)` |
| `sender_balance_before_txn` / `_after_txn` | `oldbalanceOrg` / `newbalanceOrig` | `DECIMAL(18,2)` |
| `receiver_balance_before_txn` / `_after_txn` | `oldbalanceDest` / `newbalanceDest` | `DECIMAL(18,2)` |
| `sender_account_id`, `receiver_account_id` | `nameOrig`, `nameDest` | text |
| `is_fraud` | `isFraud` (hive partition key) | not cast; inferred from the partition path |
| `is_flagged` | `isFlaggedFraud` | `BOOLEAN` |

**Derived**

- Time: `sim_day = (step-1)//24 + 1`, `hour_of_day = step % 24`, `is_night` = hour 0–6 inclusive.
- `dest_type` = first letter of trimmed, upper-cased `nameDest` (`C` customer, `M` merchant).
- `amount_band`: `0-99`, `100-999`, `1000-9999`, `10000-99999`, `100000+`.
- `drains_origin` = `amount = oldbalanceOrg`.
- `daily_cap_amount` = max amount within the same `sim_day` (a window, not the fixed 10M), and `is_daily_cap_amount` when the row equals it.
- `orig_balance_error` = `oldbalanceOrg − amount ≠ newbalanceOrig`; `dest_balance_error` = `oldbalanceDest + amount ≠ newbalanceDest`.

**DQ flags** (rows are flagged, never dropped)

- `dq_zero_amount` — `amount = 0` (16 rows, all fraud; dropping them would hide fraud).
- `dq_orig_balance_mismatch` — same expression as `orig_balance_error`.
- `dq_merchant_no_balance` — `dest_type = 'M'` but a destination balance is non-zero.

All remaining bronze columns pass through via `* EXCLUDE (...)`: `step`, `type`, `_source_file`, `ingested_at_source`.

Derived expressions are computed on the raw bronze values, not the cast decimals.

## Checks

`test_silver_transactions()` asserts row count 6,362,620, fraud count 8,213, fraud only in `TRANSFER`/`CASH_OUT`, no null `txn_id`, and 16 `dq_zero_amount` rows. See [Layer checks](../testing/layer-checks.md).

## Divergences from the backlog contract

- Names: code uses `drains_origin`, `orig_balance_error`, `dest_balance_error`, `dq_orig_balance_mismatch`; the contract says `drains_sender_balance`, `sender_balance_error`, `receiver_balance_error`, `dq_sender_balance_mismatch`.
- Missing: `is_cap_amount` (=10M) and `is_post_day17`; gold computes those inline instead. Extra: `daily_cap_amount` / `is_daily_cap_amount`.
- No `silver.dq_results` table (check name, rows failed, % failed, timestamp) is built; DQ counts live only in `gold_dq_scorecard`.

Renaming a silver column breaks the gold SQL and the gold reconciliation that reference it (`is_fraud`, `amount`, `drains_origin`, `dq_*`, `amount_band`, `hour_of_day`, `sim_day`).

## Related

- [Bronze ingestion](bronze.md) · [Gold aggregates](gold.md) · [PaySim dataset and caveats](../concepts/paysim-data.md)
