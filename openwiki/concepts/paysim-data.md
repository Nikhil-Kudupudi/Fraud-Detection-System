---
type: concept
title: PaySim dataset and caveats
description: What the PaySim source CSV contains, its known simulator artifacts (day-17 drop, 10M cap, balance leakage), and where those facts are encoded in the pipeline's checks and derived columns.
tags: [data, paysim, caveats, data-quality]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-04T00:46:34.230Z
sources:
  - id: openwiki-source-d70387625396478403744a21
    resource: repo://dashboard/app.py
  - id: openwiki-source-6c9a3b8e73fcebe72f37f961
    resource: repo://docs/business_questions.md
  - id: openwiki-source-cf5b27831ea3f65a3e47d408
    resource: repo://pipeline/gold.py
  - id: openwiki-source-f30f38e2dd9bc528a4218ad2
    resource: repo://pipeline/silver.py
generated: { by: "claude-code", at: "2026-12-04T00:46:34.230Z" }
---

# PaySim dataset and caveats

The only source is `paysim_data/dataset.csv`, a 1/4-scale PaySim synthetic mobile-money log. It is git-ignored and must be downloaded separately (e.g. from Kaggle). The facts below come from `docs/business_questions.md`, which records profiling of the full file with DuckDB.

## Shape

| Fact | Value |
|---|---|
| Rows | 6,362,620 |
| Time | `step` 1–743, one step = one simulated hour (~31 days, no calendar dates) |
| Fraud rows | 8,213 (0.129%), only in `TRANSFER` and `CASH_OUT` |
| `isFlaggedFraud` | 16 rows, all real fraud |
| Accounts | origin IDs are almost all unique (no customer history); `nameDest` starting `M` = merchant, `C` = customer |

Source columns: `step, type, amount, nameOrig, oldbalanceOrg, newbalanceOrig, nameDest, oldbalanceDest, newbalanceDest, isFraud, isFlaggedFraud`.

## Facts the pipeline hard-codes

Several profiling facts are asserted in silver (`test_silver_transactions`), so a different or truncated CSV fails the run:

- row count 6,362,620; fraud count 8,213; fraud only in `TRANSFER`/`CASH_OUT`; exactly 16 zero-amount rows.

Others drive derived columns and gold tables:

- `sim_day = (step-1)//24 + 1` and `hour_of_day = step % 24` map simulated hours onto days and hours.
- The **10,000,000 cap**: big thefts are split at exactly 10M (287 fraud rows). Gold counts `amount = 10000000` in `gold_amount_band_profile` and `gold_fraud_patterns`.
- **Account draining**: ~97.8% of fraud moves the whole origin balance; silver's `drains_origin` flags it.

## Caveats readers must respect

- **Day-17 artifact.** Legit volume collapses after simulated day 17 while fraud does not (day 31 is 100% fraud). Gold's `gold_kpi_daily.is_post_day17` marks it and the dashboard's daily chart carries a caption.
- **Balance columns are unreliable and leak the label.** Origin balances fail `old − amount = new` for 54–100% of rows depending on type, and fraud rows were cancelled, so balances are affected by `isFraud`. Use them for descriptive reporting and DQ only, never as model features.
- **Missing dimensions.** No geography, channel, device, calendar, recovery or detection-time data; questions X1–X6 in the catalogue are parked as unanswerable.

## Related

- [Bronze ingestion](../pipeline/bronze.md) · [Silver transactions](../pipeline/silver.md) · [Layer checks](../testing/layer-checks.md)
