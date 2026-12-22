# Fraud Detection System

A medallion data pipeline (Bronze → Silver → Gold) for fraud analytics on the PaySim synthetic mobile-money dataset (6.36 M transactions, ~31 simulated days). Bronze is Parquet in S3 written by DuckDB; silver and gold are dbt models on Databricks, following production data-engineering practices: layer contracts, data-quality checks, reconciliation tests and reproducible full rebuilds.

## What it answers

The gold tables answer the business questions in [docs/business_questions.md](docs/business_questions.md) (Q1–Q10, Q12, Q13):

- **Exposure:** fraud count, value and rate per transaction type, daily and hourly trends, amount bands.
- **Patterns:** account draining, 10 M cap transactions, night-time risk.
- **Control effectiveness:** precision/recall of the existing `isFlaggedFraud` rule against candidate rules.
- **Data trust:** a data-quality scorecard (balance reconciliation, zero amounts, merchant gaps).

## Architecture

```
paysim_data/dataset.csv
        │  ingestion/bronze.py  raw copy + lineage columns (_row_num, _source_file, ingest date)
        ▼
<lake>/bronze/                  Parquet in S3, values untouched = dbt source `paysim.raw_transactions` (fraud_detection.bronze)
        │  dbt staging/       stg_paysim__transactions: rename + cast only
        │  dbt intermediate/  int_transactions__enriched: time, business, DQ flags (nothing dropped)
        ▼
fraud_detection.silver          Databricks Delta tables
        │  dbt marts/         fraud/*, data_quality/*: business aggregates
        ▼
fraud_detection.gold            Databricks tables
```

Layer contracts and the gold table list are in [docs/backlog.md](docs/backlog.md#layer-contracts).

## Tech stack

| Area | Tools | Where in the repo |
|---|---|---|
| **Ingestion** | PySpark on Databricks (serverless): reads client Parquet, appends new `created_at` dates to bronze | `ingestion/bronze_databricks.py` |
| | DuckDB + Polars: earlier local bronze loader and the data simulator | `ingestion/bronze.py`, `data_simulation/` |
| **Storage** | AWS S3: client deliveries and the lake | `utils/paths.py` |
| **Table format** | Delta Lake (bronze, silver, gold) | `bronze_databricks.py`, `dbt_project.yml` |
| | Iceberg: `table_format: iceberg` on the silver (intermediate) layer only | `dbt_pipeline/dbt_project.yml` |
| **Transformation** | dbt + SQL on Databricks: staging, intermediate (silver), marts (gold), tests | `dbt_pipeline/` |
| **Orchestration** | Apache Airflow DAG submitting Databricks runs (in progress) | `dags/etl_dag.py`, `docker-compose.yaml` |
| | GitHub Actions: daily data-delivery simulation (AWS OIDC) | `.github/workflows/` |
| **ML** | scikit-learn model that labels simulated data | `ml/` |
| **Tooling** | Git and GitHub, uv, pytest | `pyproject.toml` |

> **Status notes**
> - Airflow DAG: the `silver` and `gold` tasks currently run the bronze script. They are placeholders for dbt. No task order is set yet.
> - Iceberg is set in config only. Confirm it builds on your Databricks workspace before listing it as proven.
> - DuckDB is no longer used for bronze on the Databricks path. It is not used for querying silver or gold.

## Quick start

Requires Python 3.14 and [uv](https://docs.astral.sh/uv/).

1. Download the PaySim dataset (e.g. from Kaggle) and save it as `paysim_data/dataset.csv` (it is git-ignored).
2. Install and run:

```bash
uv sync
uv run python -m dbt_pipeline.run_all  # bronze to s3://<bucket>/dev/bronze, then dbt build (models + tests) on Databricks. dev only for now
cd dbt_pipeline && uv run dbt build --select +marts.fraud  # dbt alone; `+` builds upstream too
```

Run from the repo root: paths are relative to it. dbt uses the `fraud_pipeline` profile in `~/.dbt/profiles.yml` (Databricks, OAuth).

## Repository layout

| Path | Purpose |
|---|---|
| `ingestion/bronze.py` | Ingestion (Python): source parquet → bronze, values untouched |
| `dbt_pipeline/` | dbt project root (`dbt_project.yml`; profile lives in `~/.dbt/profiles.yml`, target `dev` = Databricks catalog `fraud_detection`) |
| `dbt_pipeline/models/` | `staging/` (1:1 rename/cast), `intermediate/` (silver), `marts/` (gold). Schemas `silver` and `gold` |
| `dbt_pipeline/tests/` | Singular dbt tests: each returns failing rows. Generic tests live in the `_*.yml` next to models |
| `dbt_pipeline/macros/`, `seeds/`, `analyses/` | dbt macros, static lookup CSVs, ad-hoc version-controlled queries |
| `dbt_pipeline/run_all.py` | Orchestration: bronze → `dbt build`. Tables go live before their tests run (no write-audit-publish yet) |
| `docs/business_questions.md` | Data facts, personas and the question catalogue |
| `docs/backlog.md` | Epics, tasks and their "done when" criteria |
| `docs/agile_process.md` | How this repo is developed (sprints, workflow, definition of done) |
| `data_simulation/` | `source_faker.py`: simulates the client's deliveries, labelled by the trained model |
| `ml/` | `features.py` (shared cleaning and features), `notebooks/` (EDA, model training), `models/` (trained `.joblib` files used by the simulator) |
| `utils/` | `paths.py`, shared by ingestion, dbt runner and simulator |

## Design principles

- **Rebuild, don't patch:** every table is a single `CREATE OR REPLACE TABLE ... AS SELECT`, so reruns are idempotent.
- **Flag, never drop:** silver keeps every bronze row and marks bad ones with `dq_*` columns.
- **Reconcile every layer:** row counts and fraud totals are checked bronze → silver → gold.

## Caveats

- Data is synthetic; `step` is simulated hours, with no real calendar dates.
- Legit volume drops sharply after day 17 (a simulator artifact). Trend charts must say so.
- Balance columns are affected by the fraud label (fraud was cancelled). Use them for reporting only, **never as model features**.

## Roadmap

MVP (batch full rebuild) → rule cost model → fraud-pair reconstruction → simulated continuous data with incremental loads → orchestration → ML. See [docs/backlog.md](docs/backlog.md) and [docs/agile_process.md](docs/agile_process.md).
