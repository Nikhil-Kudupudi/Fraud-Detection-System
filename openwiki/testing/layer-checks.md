---
type: testing
title: Layer checks and reconciliation tests
description: The assert-based checks that run inside the silver and gold stages, what each guards against, how they fail, and what is not yet tested.
tags: [testing, data-quality, reconciliation]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-04T00:46:34.230Z
sources:
  - id: openwiki-source-cf5b27831ea3f65a3e47d408
    resource: repo://pipeline/gold.py
  - id: openwiki-source-f30f38e2dd9bc528a4218ad2
    resource: repo://pipeline/silver.py
generated: { by: "claude-code", at: "2026-12-04T00:46:34.230Z" }
---

# Layer checks and reconciliation tests

There is no `tests/` directory or pytest suite. Checks are plain Python `assert` statements in functions named `test_*` that the stage runners call inline, so every `run_all` is also a test run. A failed check raises `AssertionError` with an expected-vs-actual message and stops the pipeline before that stage writes its Parquet.

## Silver: `test_silver_transactions()`

Called by `run_silver_pipeline()` after the CTAS and before the `COPY`. All values are hard-coded profiling facts about the full PaySim CSV:

| Check | Guards against |
|---|---|
| `COUNT(*) = 6,362,620` | rows lost or duplicated between CSV, bronze and silver |
| `is_fraud` count = 8,213 | label lost or mis-typed after the hive round trip |
| fraud types = `{TRANSFER, CASH_OUT}` | type/label corruption |
| no null `txn_id` | lineage key missing |
| 16 `dq_zero_amount` rows | DQ flag logic drift; also proves zero-amount rows were kept, not dropped |

Running against a sample or a different PaySim extract will fail these by design.

## Gold: `test_gold_tables()`

Called by `run_gold_pipeline()` after all builds and before `write_gold_tables()`. It reconciles `gold_fraud_by_type` back to `silver_transactions`:

- `SUM(fraud_count)` equals silver's fraud row count;
- `SUM(txn_value)` equals silver's `SUM(amount)`.

The value check uses exact equality. That is safe because silver casts `amount` to `DECIMAL(18,2)`, so sums are exact decimals rather than floats (the fix in commit `b6a803b`).

## Not yet covered

- Bronze's CSV-vs-bronze row count is computed and printed but not asserted.
- Only `gold_fraud_by_type` is reconciled; the other six gold tables have no checks.
- No dashboard tests, and no CI (roadmap E9).

The definition of done in `docs/agile_process.md` requires these checks to pass on a run from a clean `lake/`.

## Related

- [Silver transactions](../pipeline/silver.md) · [Gold aggregates](../pipeline/gold.md) · [Running and developing](../operations/running-the-pipeline.md)
