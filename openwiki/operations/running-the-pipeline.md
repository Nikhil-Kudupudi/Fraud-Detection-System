---
type: operations
title: Running and developing
description: How to install, run the full pipeline or a single stage, launch the dashboard, and the development workflow (branches, definition of done, sprint roadmap) this repo follows.
tags: [operations, uv, workflow, roadmap]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-04T00:46:34.230Z
sources:
  - id: openwiki-source-693bd2aa760bbad32d82bbee
    resource: repo://docs/agile_process.md
  - id: openwiki-source-73669d088e1f444410c0bab4
    resource: repo://pipeline/bronze.py
  - id: openwiki-source-cf5b27831ea3f65a3e47d408
    resource: repo://pipeline/gold.py
  - id: openwiki-source-7e4b0c1b509bf7368ab35ea7
    resource: repo://pipeline/run_all.py
  - id: openwiki-source-f30f38e2dd9bc528a4218ad2
    resource: repo://pipeline/silver.py
generated: { by: "claude-code", at: "2026-12-04T00:46:34.230Z" }
---

# Running and developing

## Prerequisites

- Python `>=3.14` and [uv](https://docs.astral.sh/uv/). Dependencies (`pyproject.toml`): `duckdb`, `duckdb-engine`, `jupysql`, `streamlit`. There is no pytest dependency; checks are asserts inside the pipeline.
- The PaySim CSV saved as `paysim_data/dataset.csv`. It, `lake/`, `*.duckdb` and `.venv/` are git-ignored.

## Commands

Run everything **from the repo root**: all paths (`./paysim_data/...`, `lake/...`) are relative to the working directory.

```bash
uv sync
uv run python -m pipeline.run_all        # bronze -> silver -> gold, with checks
uv run streamlit run dashboard/app.py    # dashboard over lake/gold
```

Each stage module also has a `__main__` block, so a single stage can be rerun against the previous stage's Parquet output:

```bash
uv run python -m pipeline.bronze   # prints [(total_records, ingested_at_source, actual_rows)]
uv run python -m pipeline.silver   # needs lake/bronze
uv run python -m pipeline.gold     # needs lake/silver
```

`run_all` uses package-relative imports (`from .bronze import ...`), so it must be run with `-m`, not as `python pipeline/run_all.py`.

A failed check raises `AssertionError` and stops the run before that stage's Parquet is written (silver asserts before its `COPY`; gold asserts before `write_gold_tables`). Earlier stages' output is left in place. Bronze's row-count comparison is only printed, not asserted.

There is no run logging beyond `print` banners (backlog task T5.2 is open).

## Development workflow

From `docs/agile_process.md` (solo Scrum/Kanban hybrid, one-week sprints):

- Every task traces to a business question ID (Q1…) in `docs/business_questions.md` and an epic/task in `docs/backlog.md`.
- `main` is always runnable; work happens on short-lived branches (e.g. `base_pipeline_v1`) merged by PR.
- **Definition of done:** tables built with `CREATE OR REPLACE TABLE ... AS SELECT`; layer checks pass; `uv run python -m pipeline.run_all` succeeds from a clean `lake/`; dashboard shows the answer; docs updated.
- Known limits in code are marked with `shortcut:` comments (e.g. `build_rule_performance`).

## Roadmap

MVP batch full rebuild (sprints 1–4) → rule cost model and fraud-pair reconstruction (E6, E7) → simulated continuous data with incremental loads by `step` and a watermark table (E8) → orchestration and CI tests (E9) → leakage-safe ML (E10–E12). Data-gap questions X1–X6 stay blocked.

## Related

- [Quickstart](../quickstart.md) · [Medallion pipeline architecture](../architecture/medallion-pipeline.md) · [Layer checks](../testing/layer-checks.md)
