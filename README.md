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
        │  ingestion/bronze.py  raw copy + lineage columns (_row_num, _source_file, ingest date)
        ▼
<lake>/bronze/                  Parquet, values untouched = dbt source `paysim.bronze_transactions`
        │  dbt staging/       stg_paysim__transactions: rename + cast only
        │  dbt intermediate/  int_transactions__enriched: time, business, DQ flags (nothing dropped)
        ▼
<lake>/silver/                  partitioned by sim_day
        │  dbt marts/         fraud/*, data_quality/*: business aggregates
        ▼
<lake>/gold/*.parquet  ──►  dashboard/app.py (Streamlit, reads gold only)
```

Layer contracts and the gold table list are in [docs/backlog.md](docs/backlog.md#layer-contracts).

## Quick start

Requires Python 3.14 and [uv](https://docs.astral.sh/uv/).

1. Download the PaySim dataset (e.g. from Kaggle) and save it as `paysim_data/dataset.csv` (it is git-ignored).
2. Install and run:

```bash
uv sync
uv run python -m dbt_pipeline.run_all # bronze -> dbt build (models + tests) -> export, dev target: s3://<bucket>/dev/
DBT_TARGET=prod uv run python -m dbt_pipeline.run_all  # same against the prod lake: s3://<bucket>/
cd dbt_pipeline && uv run dbt build --select +marts.fraud  # dbt alone; `+` builds upstream too (dbt runs in memory, nothing is kept between runs)
uv run streamlit run dashboard/app.py    # open the dashboard
```

Run from the repo root: paths are relative to it.

## Repository layout

| Path | Purpose |
|---|---|
| `ingestion/bronze.py` | Ingestion (Python): source parquet → bronze, values untouched |
| `dbt_pipeline/` | dbt project root (`dbt_project.yml`, `profiles.yml`: `dev` = `s3://<bucket>/dev`, `prod` = `s3://<bucket>`, DuckDB in memory, nothing stored locally) |
| `dbt_pipeline/models/` | `staging/` (1:1 rename/cast), `intermediate/` (silver), `marts/` (gold). Schemas `silver` and `gold` |
| `dbt_pipeline/tests/` | Singular dbt tests: each returns failing rows. Generic tests live in the `_*.yml` next to models |
| `dbt_pipeline/macros/`, `seeds/`, `analyses/` | dbt macros, static lookup CSVs, ad-hoc version-controlled queries |
| `dbt_pipeline/run_all.py` | Orchestration: bronze → `dbt build`. dbt's on-run-end hook (`macros/export_to_lake.sql`) writes silver and gold to S3 only if every model and test passed |
| `dashboard/app.py` | Streamlit dashboard over the gold tables |
| `docs/business_questions.md` | Data facts, personas and the question catalogue |
| `docs/backlog.md` | Epics, tasks and their "done when" criteria |
| `docs/agile_process.md` | How this repo is developed (sprints, workflow, definition of done) |
| `data_simulation/` | `source_faker.py`: simulates the client's deliveries, labelled by the trained model |
| `ml/` | `features.py` (shared cleaning and features), `notebooks/` (EDA, model training), `models/` (trained `.joblib` files used by the simulator) |
| `utils/` | `paths.py` and `s3.py`, shared by ingestion, dbt runner, simulator and dashboard |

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
