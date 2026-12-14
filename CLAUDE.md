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
- Keep the SQL-first CTAS style for pipeline tables.
- Do not add tooling (dbt, Airflow, Spark) until the current code shows the problem it solves.

<!-- OPENWIKI:START -->

## OpenWiki

@AGENTS.md

<!-- OPENWIKI:END -->
