---
type: pipeline-stage
title: Gold aggregates
description: The seven gold tables built by pipeline/gold.py, their grain and business questions, the reconciliation check against silver, and the per-table Parquet export the dashboard reads.
tags: [pipeline, gold, aggregates, kpi]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-04T00:46:34.230Z
sources:
  - id: openwiki-source-cf5b27831ea3f65a3e47d408
    resource: repo://pipeline/gold.py
generated: { by: "claude-code", at: "2026-12-04T00:46:34.230Z" }
---

# Gold aggregates

`pipeline/gold.py` turns `silver_transactions` into small business-ready tables, one per group of questions in `docs/business_questions.md`. Entry point: `run_gold_pipeline()`.

## Run order

1. `load_silver_transactions()` — recreate `silver_transactions` from `lake/silver/transactions/*/*.parquet` (hive partitioning restores `sim_day`). Gold therefore depends on silver's Parquet, not on the in-memory table.
2. Seven `build_*` functions, each one `CREATE OR REPLACE TABLE ... AS SELECT`.
3. `test_gold_tables()` — reconciliation asserts (see [Layer checks](../testing/layer-checks.md)).
4. `write_gold_tables()` — `COPY <table> TO 'lake/gold/<table>.parquet'` for every name in `GOLD_TABLES`.

## Tables

| Table | Grain | Questions | Key columns |
|---|---|---|---|
| `gold_fraud_by_type` | `type` | Q1–Q3 | `txn_count`, `txn_value`, `fraud_count`, `fraud_value`, `fraud_rate`, `value_exposure_ratio` |
| `gold_kpi_daily` | `sim_day × type` | Q4 | counts/values per day, `is_post_day17 = sim_day > 17`, `fraud_value` null-filled to 0 |
| `gold_kpi_hourly_risk` | `hour_of_day` | Q5 | `txn_count`, `fraud_count`, `fraud_rate` |
| `gold_amount_band_profile` | `amount_band × is_fraud` | Q6 | `txn_count`, `txn_value`, `at_cap_count` (amount = 10,000,000) |
| `gold_fraud_patterns` | single row | Q7 | `fraud_total`, `drains_origin_count/share`, `at_cap_count/share` |
| `gold_rule_performance` | single row | Q8 (partial) | `total_txns`, `TP`, `FP`, `FN`, `TN` for `is_flagged` vs `is_fraud` |
| `gold_dq_scorecard` | single row | Q12 (partial) | count and share for zero amount, origin-balance mismatch, merchant-with-balance |

Rates are computed as integer `count(*)` divided by `count(*)`; DuckDB's `/` returns a floating-point result, so they are fractions in `[0, 1]`, not percentages.

## Known gaps vs the backlog contract

- `gold_rule_performance` carries a `shortcut:` comment: only the existing `isFlaggedFraud` rule is scored; there is no `rule_name` grain, no TRANSFER > 200k rule (Q9), no candidate rules (Q10), and no precision/recall columns. The plan is one `UNION ALL` branch per rule.
- `gold_fraud_patterns` is a single row rather than one row per pattern, and excludes TRANSFER→CASH_OUT pair matching (Q15, later).
- `gold_dq_scorecard` is one wide row, not one row per check, and does not yet answer Q13 (bronze→silver completeness).
- `GOLD_TABLES` is the export list; a new `build_*` function also needs a call in `run_gold_pipeline()` and an entry in `GOLD_TABLES`, or the dashboard cannot read it.

## Related

- [Silver transactions](silver.md) · [Streamlit dashboard](../dashboard/streamlit-dashboard.md) · [Layer checks](../testing/layer-checks.md)
