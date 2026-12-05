---
type: quickstart
title: Quickstart
description: Get the PaySim fraud medallion pipeline and Streamlit dashboard running, and find the right wiki page for a given task.
tags: [quickstart, overview, navigation]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-04T00:46:34.230Z
sources:
  - id: openwiki-source-7e4b0c1b509bf7368ab35ea7
    resource: repo://pipeline/run_all.py
  - id: openwiki-source-05ccef8d4cf1698187f20464
    resource: repo://pyproject.toml
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
generated: { by: "claude-code", at: "2026-12-04T00:46:34.230Z" }
---

# Quickstart

A DuckDB + Parquet medallion pipeline (bronze → silver → gold) and a Streamlit dashboard for fraud analytics on the PaySim synthetic mobile-money dataset (6.36 M transactions, ~31 simulated days).

## Run it

1. Install Python 3.14 and uv.
2. Save the PaySim CSV as `paysim_data/dataset.csv` (git-ignored).
3. From the repo root:

```bash
uv sync
uv run python -m pipeline.run_all        # bronze -> silver -> gold, checks included
uv run streamlit run dashboard/app.py
```

`run_all()` in `pipeline/run_all.py` calls `run_bronze_data()`, `run_silver_pipeline()` and `run_gold_pipeline()` in order. Output lands in `lake/` (git-ignored).

## Where to go

| I want to… | Read |
|---|---|
| Understand the overall flow and design rules | [Medallion pipeline architecture](architecture/medallion-pipeline.md) |
| Know what the source data contains and its traps | [PaySim dataset and caveats](concepts/paysim-data.md) |
| Change ingestion or lineage columns | [Bronze ingestion](pipeline/bronze.md) |
| Add or rename a cleaned/derived column or DQ flag | [Silver transactions](pipeline/silver.md) |
| Add a KPI table or extend rule performance | [Gold aggregates](pipeline/gold.md) |
| Add a chart or tab | [Streamlit dashboard](dashboard/streamlit-dashboard.md) |
| Understand or add checks | [Layer checks and reconciliation tests](testing/layer-checks.md) |
| Run a single stage, follow the dev workflow, see the roadmap | [Running and developing](operations/running-the-pipeline.md) |

Project docs in the repo: `docs/business_questions.md` (question catalogue Q1–Q16, X1–X6), `docs/backlog.md` (epics, tasks, layer contracts), `docs/agile_process.md` (workflow, definition of done).
