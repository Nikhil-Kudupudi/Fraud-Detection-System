# How this repo is developed (Agile)

A lightweight Scrum/Kanban hybrid for a solo developer acting as both product owner (the business questions) and engineer (the pipeline). The goal is to ship a working, demoable increment every sprint, MVP first, and grow it the way a real production data platform grows.

## 1. Principles

1. **Business questions drive the work.** Every task traces to a question ID (Q1…) in [business_questions.md](business_questions.md). No question, no task.
2. **Vertical slices over horizontal layers.** A slice is done when a question goes from CSV to a visible answer on the dashboard, not when one layer is "finished".
3. **MVP first, then evolve.** Phase 1 is a batch, full-rebuild pipeline. Incremental/continuous loads come only after the MVP demo. No speculative "for later" code.
4. **Working software is the measure.** `run_all` passes its checks and the dashboard shows the answer.
5. **Small, reversible changes.** Short-lived branches, small commits, easy reviews.

## 2. Artifacts

| Artifact | Where | Notes |
|---|---|---|
| Product backlog | [backlog.md](backlog.md) | Epics (E0…E12) split into tasks (T1.1…), each with a *Done when* |
| Priority queues | backlog.md | **NOW** (current sprint) · **NEXT** (after MVP demo) · **LATER** (data science) · **BLOCKED** (needs data we don't have) |
| Question catalogue | [business_questions.md](business_questions.md) | Acts as the user stories: persona + question + status |
| Sprint log | Section 7 below | Goal, scope and outcome per sprint |
| Increment | `main` branch | Always runnable end to end |

**User story format** (for new work):
> As a *Head of Fraud* I want *fraud rate by hour of day* so that *I can staff alert review at night*. → Q5 → `gold.kpi_hourly_risk`.

## 3. Cadence

One-week sprints.

| Ceremony | When | Output |
|---|---|---|
| Sprint planning | Start of the week | Sprint goal + tasks pulled from NOW into the sprint log |
| Daily check-in | Each working session, 5 min | What's done, what's next, what's blocked (note it in the sprint log) |
| Backlog refinement | Mid-sprint | Split large epics, write *Done when* criteria, re-rank NEXT |
| Sprint review / demo | End of the week | Run the pipeline and walk the dashboard against the sprint goal |
| Retrospective | After the review | One thing to keep, one to change, recorded in the sprint log |

## 4. Workflow (Kanban board)

```
Backlog → Ready → In progress → Review → Done
```

- **Ready** means the task has a question ID, a *Done when* and no unmet dependency.
- **WIP limit: 2** tasks in progress at once.
- Board lives in the backlog file (or GitHub Projects if it grows).

## 5. Branching and commits

- `main` is always runnable. Work happens on short-lived branches named after the work, e.g. `base_pipeline_v1`, `feat/e3-rule-performance`, `fix/gold-decimal-cast`.
- One task per commit where possible; the message says what changed and why, and references the task (`T3.6: add gold_rule_performance`).
- Merge to `main` via a pull request with a short self-review against the Definition of Done.

## 6. Definition of Ready / Done

**Ready**
- [ ] Linked to a question ID and an epic
- [ ] *Done when* written
- [ ] Dependencies done

**Done**
- [ ] Tables built with `CREATE OR REPLACE TABLE ... AS SELECT` (idempotent rerun)
- [ ] Layer checks pass: row counts reconcile, fraud totals match, no rows silently dropped
- [ ] `uv run python -m dbt_pipeline.run_all` succeeds from a clean `lake/`
- [ ] Dashboard shows the answer (for gold/dashboard tasks)
- [ ] Docs updated (README, layer contract, caveats) if behaviour changed
- [ ] Merged to `main`

## 7. Release roadmap (sprints)

| Sprint | Goal | Epics | Status |
|---|---|---|---|
| 1 | Setup + raw data landed | E0, E1 | Done |
| 2 | Clean, trusted silver layer | E2 | Done |
| 3 | Gold aggregates for all MVP questions | E3 | In progress |
| 4 | **MVP demo:** dashboard answers Q1–Q10, Q12, Q13; README and run logging | E4, E5 | In progress |
| 5 | Rule cost model (Q11) and fraud-pair reconstruction (Q15) | E6, E7 | Next |
| 6 | Streaming simulation: replay producer, micro-batch ingest, watermark table | E8 | Next |
| 7 | Orchestration (Dagster/Prefect or dbt-duckdb) and tests in CI | E9 | Next |
| 8 | Data science: leakage-safe feature table, baseline models, artifact sensitivity | E10–E12 | Later |
| 9 | AI engineering: real-time scoring on the stream, model monitoring, LLM analyst over gold | E13–E15 | Later |

BLOCKED items (X1–X6) stay parked and are reported to stakeholders as "needs more data".

### Sprint log

```
## Sprint N (YYYY-MM-DD → YYYY-MM-DD)
Goal:
Committed: T…, T…
Done:
Carried over:
Retro: keep … / change …
```
