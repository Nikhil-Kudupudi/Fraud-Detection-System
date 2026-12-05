---
type: component
title: Streamlit dashboard
description: The Streamlit app in dashboard/app.py, its four tabs, which gold Parquet table each section reads, and the gold-only read contract.
tags: [dashboard, streamlit, gold]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-04T00:46:34.230Z
sources:
  - id: openwiki-source-d70387625396478403744a21
    resource: repo://dashboard/app.py
generated: { by: "claude-code", at: "2026-12-04T00:46:34.230Z" }
---

# Streamlit dashboard

`dashboard/app.py` is a single-script Streamlit app titled "PaySim Fraud Analytics". Run it from the repo root with `uv run streamlit run dashboard/app.py`.

## Data access

A single helper, `read(table)`, runs `SELECT * FROM read_parquet('lake/gold/<table>.parquet')` through DuckDB and returns a pandas DataFrame. The dashboard never touches bronze, silver or the source CSV, so it only works after the gold stage has written `lake/gold/` (see [Gold aggregates](../pipeline/gold.md)). The path is relative, so the working directory must be the repo root. There is no caching (`st.cache_data`); every rerun re-reads the Parquet files.

## Layout

| Tab | Section | Gold table | Visual |
|---|---|---|---|
| Executive overview | Exposure and scale (Q1–Q3) | `gold_fraud_by_type` | table + bar chart of `fraud_value` by type |
| When and how | Daily trend (Q4) | `gold_kpi_daily` | line chart of `txn_count` and `fraud_count` summed per `sim_day`, with the day-17 caption |
| | Hourly risk (Q5) | `gold_kpi_hourly_risk` | bar chart of `fraud_rate` by `hour_of_day` |
| | Amount bands (Q6) | `gold_amount_band_profile` | table |
| | Fraud patterns (Q7) | `gold_fraud_patterns` | table |
| Control effectiveness | Rule performance (Q8–Q10) | `gold_rule_performance` | table |
| Data quality | DQ scorecard (Q12–Q13) | `gold_dq_scorecard` | table |

The daily chart collapses the `sim_day × type` grain of `gold_kpi_daily` in pandas (`groupby("sim_day")`), so per-type daily trends are available in the table but not charted.

## Extending

Add a gold table to `GOLD_TABLES` in `pipeline/gold.py` so it is exported, then call `read("<table>")` in the relevant tab. Column renames in gold break the charts that index columns by name (`type`, `fraud_value`, `sim_day`, `hour_of_day`, `fraud_rate`).

## Related

- [Gold aggregates](../pipeline/gold.md) · [PaySim dataset and caveats](../concepts/paysim-data.md)
