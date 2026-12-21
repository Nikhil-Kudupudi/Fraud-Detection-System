# Backlog: PaySim Medallion Pipeline and Fraud Dashboard

Question IDs (Q1…, X1…) refer to [business_questions.md](business_questions.md).
Stack: **DuckDB + Parquet** locally, one Python module per layer (SQL inline), and a **Streamlit** dashboard. Swap in dbt-duckdb or Spark later without changing the layer design.

Status key: ✅ done · 🟡 partial (gap noted) · ⬜ not started. Synced with the code on 2026-12-03.

## Layout

```
paysim_data/dataset.csv            # source (keep out of git)
<lake>/bronze/                     # <lake> = s3://fraud-detection-pipeline-nikhil (prod) or .../dev (dev); raw parquet, untouched values; hive-partitioned by ingested_at_source, type, isFraud
<lake>/silver/                     # typed, cleaned, enriched, partitioned by sim_day
<lake>/silver/dq_results/          # ⬜ not built yet: one row per DQ check run
<lake>/gold/<table>.parquet        # one file per gold table, read by the dashboard
ingestion/bronze.py                # ingestion (Python)
dbt_pipeline/dbt_project.yml      # dbt project root; profiles.yml: dev (local) / prod (S3)
dbt_pipeline/models/staging/paysim/  # source + stg_paysim__transactions (rename, cast)
dbt_pipeline/models/intermediate/fraud/  # int_transactions__enriched = silver
dbt_pipeline/models/marts/{fraud,data_quality}/  # gold tables
dbt_pipeline/tests/*.sql          # singular dbt tests: return failing rows
dbt_pipeline/run_all.py           # orchestration: bronze -> dbt build -> export
dashboard/app.py
tests/test_all.py                  # pytest: runs the whole pipeline
```

## Layer contracts

**Bronze: `fraud_data` → `lake/bronze/transactions`.** A raw copy, so any later layer can be rebuilt from it.
- All 11 source columns, values unchanged (types auto-detected by `read_csv`), plus `_row_num`, `_source_file`, `ingested_at_source` (run date, `YYYY-MM-DD`).
- Row count must equal the CSV (6,362,620). 🟡 Computed and printed, not asserted (enforced indirectly by the silver row-count test).

**Silver: `silver_transactions` → `lake/silver/transactions`.** One clean row per transaction. **Nothing is dropped, only flagged** (dropping the 16 zero-amount fraud rows would hide fraud).
- `txn_id` (surrogate from `_row_num`), snake_case names (`sender_account_id`, `receiver_account_id`, `sender_balance_before_txn`, `sender_balance_after_txn`, `receiver_balance_before_txn`, `receiver_balance_after_txn`, `is_fraud`, `is_flagged`).
- Types: ints, `DECIMAL(18,2)` amounts and balances, `is_flagged` cast to `BOOLEAN`. 🟡 `is_fraud` is not cast; its type is inferred from the bronze hive partition path.
- Derived: `sim_day = (step-1)//24 + 1`, `hour_of_day = step % 24`, `is_night` (00–06), `dest_type` (C/M), `amount_band` (`0-99`, `100-999`, `1000-9999`, `10000-99999`, `100000+`), `drains_origin` (amount = sender balance), `orig_balance_error`, `dest_balance_error`, `daily_cap_amount` / `is_daily_cap_amount` (max amount within the sim_day).
- ⬜ Not built yet: `is_cap_amount` (= 10M; gold filters `amount = 10000000` inline) and `is_post_day17` (gold `gold_kpi_daily` computes it).
- DQ flags: `dq_zero_amount`, `dq_orig_balance_mismatch`, `dq_merchant_no_balance`.
- Passed through from bronze: `step`, `type`, `_source_file`, `ingested_at_source`.
- ⬜ `silver.dq_results`: check name, rows failed, % failed, run timestamp.

**Gold: business-ready tables** (dbt model in `dbt_pipeline/models/marts/`, DuckDB table `gold.<name>`, exported to `<lake>/gold/<name>.parquet`; the `gold_` prefixes below are the old names).
| Table | Grain (built) | Answers | Status |
|---|---|---|---|
| `gold_fraud_by_type` | type | Q1, Q2, Q3 | ✅ |
| `gold_kpi_daily` | sim_day × type | Q4 | ✅ |
| `gold_kpi_hourly_risk` | hour_of_day | Q5 | ✅ |
| `gold_amount_band_profile` | amount_band × is_fraud | Q6 | ✅ |
| `gold_fraud_patterns` | single row (drains, cap) | Q7 | ✅ (pair pattern is Q15, see E7) |
| `gold_rule_performance` | single row, `isFlaggedFraud` only | Q8 (partial) | 🟡 target grain: rule_name, Q8–Q10 |
| `gold_dq_scorecard` | single wide row | Q12 (partial) | 🟡 target grain: check; Q13 missing |

---

## Queue: NOW (MVP sprint, do in order)

### E0: Project setup
- ✅ **T0.1** `git init`, `.gitignore` (`.venv/`, `node_modules/`, `paysim_data/*.csv`, `lake/`, `*.duckdb`). *Done when:* clean `git status`, CSV not tracked.
- 🟡 **T0.2** Create the folder layout above and a `dbt_pipeline/run_all.py` entry point. *Done when:* `uv run python -m dbt_pipeline.run_all` runs. *Gap:* no `tests/` folder.
- 🟡 **T0.3** Add dependencies: `pytest`, `streamlit`, `plotly` on Python 3.14. *Done when:* `uv sync` succeeds. *Gap:* `streamlit` added; `pytest` and `plotly` not added (dashboard uses Streamlit's built-in charts).

### E1: Bronze ingestion (depends on E0)
- 🟡 **T1.1** Load the CSV into `lake/bronze/transactions` as Parquet with the metadata columns. *Done when:* row count = 6,362,620 and the schema matches the contract. *Gap:* types are auto-detected, not explicit.
- ✅ **T1.2** Make the load idempotent (`CREATE OR REPLACE` + `COPY ... OVERWRITE`). *Done when:* two runs give the same row count.
- 🟡 **T1.3** Test: bronze row count = CSV row count. *Gap:* both counts are returned and printed but not asserted.

### E2: Silver cleaning and enrichment (depends on E1)
- ✅ **T2.1** Rename and cast columns, add `txn_id`. (Follow-up: cast `is_fraud` to `BOOLEAN` explicitly.)
- 🟡 **T2.2** Add the time fields (`sim_day`, `hour_of_day`, `is_night`, `is_post_day17`). *Gap:* `is_post_day17` lives in gold only.
- 🟡 **T2.3** Add the business fields (`dest_type`, `amount_band`, `drains_origin`, `is_cap_amount`, balance-error columns). *Gap:* `is_cap_amount` missing; `daily_cap_amount` / `is_daily_cap_amount` added instead.
- 🟡 **T2.4** Add the DQ flag columns and write `silver.dq_results`. *Gap:* flags done, `dq_results` not built.
- ✅ **T2.5** Write silver partitioned by `sim_day`.
- ✅ **T2.6** Tests (`test_silver_transactions`): silver count = 6,362,620. `is_fraud` total = 8,213. Fraud only in TRANSFER/CASH_OUT. No null `txn_id`. 16 `dq_zero_amount` rows.

### E3: Gold aggregates (depends on E2)
- ✅ **T3.1** `gold_fraud_by_type` (Q1–Q3)
- ✅ **T3.2** `gold_kpi_daily` (Q4)
- ✅ **T3.3** `gold_kpi_hourly_risk` with fraud rate per hour (Q5)
- ✅ **T3.4** `gold_amount_band_profile` (Q6)
- ✅ **T3.5** `gold_fraud_patterns`: % draining, count at cap (Q7)
- 🟡 **T3.6** `gold_rule_performance`: TP, FP, FN, precision, recall, alert count, fraud value caught/missed for the `isFlaggedFraud`, `TRANSFER>200k` and 2–3 candidate rules (Q8–Q10). *Gap:* only `isFlaggedFraud` TP/FP/FN/TN; no `rule_name` grain, other rules, precision/recall or value caught/missed (`shortcut:` in `gold_rule_performance.sql`).
- 🟡 **T3.7** `gold_dq_scorecard` (Q12, Q13). *Gap:* zero-amount, origin-balance mismatch and merchant-balance counts/shares only; no bronze→silver completeness (Q13), one wide row instead of one row per check.
- 🟡 **T3.8** Tests (`test_gold_tables`): reconcile gold totals back to silver (fraud count, total amount). *Gap:* only `gold_fraud_by_type` is reconciled.

### E4: Dashboard (depends on E3; reads gold only)
- 🟡 **T4.1** Page "Executive overview": KPI tiles (volume, value, fraud count, fraud value, exposure %), fraud by type. *Gap:* fraud-by-type table and bar chart only, no KPI tiles.
- ✅ **T4.2** Page "When and how": daily trend with a day-17 caption, hour-of-day fraud-rate chart, amount bands (table), fraud patterns (table).
- 🟡 **T4.3** Page "Control effectiveness": rule comparison table and recall vs alert-volume chart. *Gap:* raw `gold_rule_performance` table only (blocked on T3.6).
- 🟡 **T4.4** Page "Data quality": DQ scorecard plus the leakage note about balance columns. *Gap:* leakage note missing.
- *Done when:* every MVP question (Q1–Q10, Q12, Q13) is visibly answered on some page. *Open:* Q8 partial, Q9, Q10, Q13.

### E5: Ops hygiene (can run alongside E3/E4)
- ✅ **T5.1** A `README.md` with how to run, the layer contracts, and the caveats.
- ⬜ **T5.2** Simple run logging (rows in/out per layer, duration). Currently only `print` banners.

---

## Queue: NEXT (after the MVP demo)
- **E6 Rule cost model (Q11):** parameters for investigation cost and loss per missed fraud, a `gold.rule_cost_curve`, and a dashboard slider.
- **E7 Fraud pair reconstruction (Q15):** match TRANSFER→CASH_OUT on step + amount, then `gold.fraud_pairs` with match confidence.
- **E8 Streaming simulation:** a replay producer reads the CSV and emits one `step` (simulated hour) at a time as micro-batch files into a landing folder, at a configurable speed. Bronze ingests only new files, silver and gold process only new `step` ranges, tracked in a watermark table. The dashboard refreshes as data arrives.
- **E9 Orchestration:** wrap the layers as Dagster/Prefect assets, or dbt-duckdb models with dbt tests.

## Queue: LATER (data science phase)
- **E10 ML feature table (Q14):** `gold.ml_features` with leakage-safe features only (type, amount, hour, dest_type, amount_band). Balance columns are excluded.
- **E11 Baseline model:** logistic regression and gradient boosting, split by time (train days 1–20, test 21–31), PR-AUC as the metric.
- **E12 Artifact sensitivity (Q16):** evaluate on days ≤ 17 vs after day 17.
- **E13 Real-time scoring:** load the baseline model, score each micro-batch from E8, write `gold.scored_transactions` (score, alert yes/no), and show alerts live on the dashboard.
- **E14 Model operations:** track experiments and model versions, monitor score and feature drift on the stream, and set a retrain trigger.
- **E15 LLM analyst (AI engineering):** an assistant that answers questions over gold tables only (read-only SQL tool) and explains a flagged transaction in plain language. Evaluate it against Q1–Q13 answers with known results.

## Queue: BLOCKED (needs data the client doesn't have here)
- X1 customer history · X2 mule networks · X3 geo/channel/device · X4 calendar seasonality · X5 recoveries · X6 detection latency.
  *Action:* tell the client these are out of scope until those sources exist.
