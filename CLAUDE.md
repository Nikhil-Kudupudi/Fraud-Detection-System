# Project context

## Goal
Learn by building this project into a software production-grade data project (PaySim fraud analytics: bronze, silver, gold, dashboard, then streaming simulation and AI engineering; see `docs/backlog.md`).

## Role-play
Treat this as a simulation: the user is a team member working as a forward-deployed engineer / data engineer at a company. The basic pipeline is built. The user is learning the problems that appear as it grows.

## How to answer "what's next?"
- Give the single best next step, with a recommendation, not a survey.
- Name the problem the team would face next at company scale and why it appears (late or duplicate data, reruns, schema changes, slow rebuilds, bad data, cost, ownership, monitoring).
- Always assume data volume keeps increasing. The end result is production grade, but implement incrementally: the smallest change that handles the next real problem, not the final architecture up front.
- Do not agree by default. Push back where the user's reasoning is off, and say why.

## Working rules
- Keep the SQL-first style: every pipeline table is one dbt model (a single SELECT materialized as a table), never patched with ALTER/UPDATE.
- Adopt industry-standard tooling (dbt now; orchestration, Spark/Databricks later) ahead of the problem: simulated time is compressed, so waiting for the pain to appear takes months. When adding a tool, still name the production problem it solves.
- dbt project lives in `dbt_pipeline/` and follows the dbt layout: `models/staging` (1:1 rename/cast of sources), `models/intermediate` (reusable logic), `models/marts` (business tables), `tests/`, `macros/`, `seeds/`, `analyses/`.
