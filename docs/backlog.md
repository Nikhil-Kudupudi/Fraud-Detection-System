# Backlog: PaySim Medallion Pipeline and Fraud Dashboard

Question IDs (Q1…, X1…) refer to [business_questions.md](business_questions.md).
Stack assumption: **DuckDB + Parquet** locally (already in `pyproject.toml`), Python scripts or SQL files per layer, and a **Streamlit** dashboard. Swap in dbt-duckdb or Spark later without changing the layer design.

## Target layout

```
paysim_data/dataset.csv            # source (keep out of git)
lake/bronze/transactions/          # raw parquet, untouched values
lake/silver/transactions/          # typed, cleaned, enriched, partitioned by sim_day
lake/silver/dq_results/            # one row per DQ check run
lake/gold/*.parquet                # aggregates the dashboard reads
pipeline/bronze.sql|py  silver.sql|py  gold.sql|py  run_all.py
dashboard/app.py
tests/
```

## Layer contracts

**Bronze: `bronze.transactions`.** A raw copy, so any later layer can be rebuilt from it.
- All 11 source columns, values unchanged, plus `_row_num`, `_source_file`, `_ingested_at`.
- Row count must equal the CSV (6,362,620).

**Silver: `silver.transactions`.** One clean row per transaction. **Nothing is dropped, only flagged** (dropping the 16 zero-amount fraud rows would hide fraud).
- `txn_id` (surrogate from `_row_num`), snake_case names (`sender_account_id`, `receiver_account_id`, `sender_balance_before_txn`, `sender_balance_after_txn`, `receiver_balance_before_txn`, `receiver_balance_after_txn`, `is_fraud`, `is_flagged`).
- Correct types: ints, `DECIMAL(18,2)` amounts, booleans for the flags.
- Derived: `sim_day = (step-1)//24 + 1`, `hour_of_day = step % 24`, `is_night` (00–06), `dest_type` (C/M), `amount_band`, `drains_sender_balance` (amount = sender balance), `sender_balance_error`, `receiver_balance_error`, `is_cap_amount` (= 10M), `is_post_day17` (artifact marker).
- DQ flags: `dq_zero_amount`, `dq_sender_balance_mismatch`, `dq_merchant_no_balance`.
- `silver.dq_results`: check name, rows failed, % failed, run timestamp.

**Gold: business-ready tables.**
| Table | Grain | Answers |
|---|---|---|
| `gold.fraud_by_type` | type | Q1, Q2, Q3 |
| `gold.kpi_daily` | sim_day × type | Q4 |
| `gold.kpi_hourly_risk` | hour_of_day | Q5 |
| `gold.amount_band_profile` | amount_band × is_fraud | Q6 |
| `gold.fraud_patterns` | pattern (drains, cap, pair) | Q7 |
| `gold.rule_performance` | rule_name | Q8, Q9, Q10 |
| `gold.dq_scorecard` | check | Q12, Q13 |

---

## Queue: NOW (MVP sprint, do in order)

### E0: Project setup
- **T0.1** `git init`, `.gitignore` (`.venv/`, `node_modules/`, `paysim_data/*.csv`, `lake/`). *Done when:* clean `git status`, CSV not tracked.
- **T0.2** Create the folder layout above and a `pipeline/run_all.py` entry point. *Done when:* `uv run python pipeline/run_all.py` runs (even if empty).
- **T0.3** Add dev dependencies: `pytest`, `streamlit`, `plotly` (check they support Python 3.14; otherwise pin the project to 3.12). *Done when:* `uv sync` succeeds.

### E1: Bronze ingestion (depends on E0)
- **T1.1** Load the CSV into `lake/bronze/transactions` as Parquet with explicit column types and the metadata columns. *Done when:* row count = 6,362,620 and the schema matches the contract.
- **T1.2** Make the load idempotent (rerunning overwrites, never duplicates). *Done when:* two runs give the same row count.
- **T1.3** Test: bronze row count = CSV line count − 1.

### E2: Silver cleaning and enrichment (depends on E1)
- **T2.1** Rename and cast columns, add `txn_id`.
- **T2.2** Add the time fields (`sim_day`, `hour_of_day`, `is_night`, `is_post_day17`).
- **T2.3** Add the business fields (`dest_type`, `amount_band`, `drains_origin`, `is_cap_amount`, balance-error columns).
- **T2.4** Add the DQ flag columns and write `silver.dq_results`.
- **T2.5** Write `silver.transactions` partitioned by `sim_day`.
- **T2.6** Tests: silver count = bronze count. `is_fraud` total = 8,213. Fraud appears only in TRANSFER/CASH_OUT. No null `txn_id`. 16 `dq_zero_amount` rows.

### E3: Gold aggregates (depends on E2)
- **T3.1** `gold.fraud_by_type` (Q1–Q3)
- **T3.2** `gold.kpi_daily` (Q4)
- **T3.3** `gold.kpi_hourly_risk` with fraud rate per hour (Q5)
- **T3.4** `gold.amount_band_profile` (Q6)
- **T3.5** `gold.fraud_patterns`: % draining, count at cap (Q7)
- **T3.6** `gold.rule_performance`: TP, FP, FN, precision, recall, alert count, fraud value caught/missed for the `isFlaggedFraud`, `TRANSFER>200k` and 2–3 candidate rules (Q8–Q10)
- **T3.7** `gold.dq_scorecard` (Q12, Q13)
- **T3.8** Tests: reconcile gold totals back to silver (fraud count, total amount).

### E4: Dashboard (depends on E3; reads gold only)
- **T4.1** Page "Executive overview": KPI tiles (volume, value, fraud count, fraud value, exposure %), fraud by type.
- **T4.2** Page "When and how": daily trend with a day-17 annotation, hour-of-day fraud-rate chart, amount bands.
- **T4.3** Page "Control effectiveness": rule comparison table and recall vs alert-volume chart.
- **T4.4** Page "Data quality": DQ scorecard plus the leakage note about balance columns.
- *Done when:* every MVP question (Q1–Q10, Q12, Q13) is visibly answered on some page.

### E5: Ops hygiene (can run alongside E3/E4)
- **T5.1** A `README.md` with how to run, the layer contracts, and the caveats.
- **T5.2** Simple run logging (rows in/out per layer, duration).

---

## Queue: NEXT (after the MVP demo)
- **E6 Rule cost model (Q11):** parameters for investigation cost and loss per missed fraud, a `gold.rule_cost_curve`, and a dashboard slider.
- **E7 Fraud pair reconstruction (Q15):** match TRANSFER→CASH_OUT on step + amount, then `gold.fraud_pairs` with match confidence.
- **E8 Incremental loads:** process by `step` range (simulate hourly arrivals), with a watermark table.
- **E9 Orchestration:** wrap the layers as Dagster/Prefect assets, or dbt-duckdb models with dbt tests.

## Queue: LATER (data science phase)
- **E10 ML feature table (Q14):** `gold.ml_features` with leakage-safe features only (type, amount, hour, dest_type, amount_band). Balance columns are excluded.
- **E11 Baseline model:** logistic regression and gradient boosting, split by time (train days 1–20, test 21–31), PR-AUC as the metric.
- **E12 Artifact sensitivity (Q16):** evaluate on days ≤ 17 vs after day 17.

## Queue: BLOCKED (needs data the client doesn't have here)
- X1 customer history · X2 mule networks · X3 geo/channel/device · X4 calendar seasonality · X5 recoveries · X6 detection latency.
  *Action:* tell the client these are out of scope until those sources exist.
