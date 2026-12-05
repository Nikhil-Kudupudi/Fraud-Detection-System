# Fraud Detection System

A medallion data pipeline (Bronze → Silver → Gold) and Streamlit dashboard for fraud analytics on the PaySim synthetic mobile-money dataset (6.36 M transactions, ~31 simulated days). Built with DuckDB and Parquet, following production data-engineering practices: layer contracts, data-quality checks, reconciliation tests and reproducible full rebuilds.

## What it answers

The MVP dashboard answers the business questions in [docs/business_questions.md](docs/business_questions.md) (Q1–Q10, Q12, Q13):

- **Exposure:** fraud count, value and rate per transaction type, daily and hourly trends, amount bands.
- **Patterns:** account draining, 10 M cap transactions, night-time risk.
- **Control effectiveness:** precision/recall of the existing `isFlaggedFraud` rule against candidate rules.
- **Data trust:** a data-quality scorecard (balance reconciliation, zero amounts, merchant gaps).

## Architecture

```
paysim_data/dataset.csv
        │  pipeline/bronze.py   raw copy + lineage columns (_row_num, _source_file, ingest date)
        ▼
lake/bronze/transactions/       Parquet, values untouched
        │  pipeline/silver.py   typed, renamed, enriched, DQ-flagged (nothing dropped)
        ▼
lake/silver/transactions/
        │  pipeline/gold.py     business aggregates + reconciliation tests
        ▼
lake/gold/*.parquet  ──►  dashboard/app.py (Streamlit, reads gold only)
```

Layer contracts and the gold table list are in [docs/backlog.md](docs/backlog.md#layer-contracts).

## Quick start

Requires Python 3.14 and [uv](https://docs.astral.sh/uv/).

1. Download the PaySim dataset (e.g. from Kaggle) and save it as `paysim_data/dataset.csv` (it is git-ignored).
2. Install and run:

```bash
uv sync
uv run python -m pipeline.run_all        # bronze -> silver -> gold, with built-in checks
uv run streamlit run dashboard/app.py    # open the dashboard
```

Run from the repo root: paths are relative to it.

## Repository layout

| Path | Purpose |
|---|---|
| `pipeline/` | One module per layer, plus `run_all.py` as the entry point |
| `dashboard/app.py` | Streamlit dashboard over the gold tables |
| `docs/business_questions.md` | Data facts, personas and the question catalogue |
| `docs/backlog.md` | Epics, tasks and their "done when" criteria |
| `docs/agile_process.md` | How this repo is developed (sprints, workflow, definition of done) |
| `notebooks/` | Exploratory analysis |

## Design principles

- **Rebuild, don't patch:** every table is a single `CREATE OR REPLACE TABLE ... AS SELECT`, so reruns are idempotent.
- **Flag, never drop:** silver keeps every bronze row and marks bad ones with `dq_*` columns.
- **Reconcile every layer:** row counts and fraud totals are checked bronze → silver → gold.
- **Dashboard reads gold only.**

## Caveats

- Data is synthetic; `step` is simulated hours, with no real calendar dates.
- Legit volume drops sharply after day 17 (a simulator artifact). Trend charts must say so.
- Balance columns are affected by the fraud label (fraud was cancelled). Use them for reporting only, **never as model features**.

## Roadmap

MVP (batch full rebuild) → rule cost model → fraud-pair reconstruction → simulated continuous data with incremental loads → orchestration → ML. See [docs/backlog.md](docs/backlog.md) and [docs/agile_process.md](docs/agile_process.md).
