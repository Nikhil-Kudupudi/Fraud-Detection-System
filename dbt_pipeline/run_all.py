"""Orchestration: bronze ingestion (Python), then `dbt build` (models + tests).

Bronze is parquet in S3 (DuckDB). dbt builds silver and gold as tables in Databricks (catalog fraud_detection),
using the profile in ~/.dbt/profiles.yml.

shortcut: tables go live before their tests run. A failing test (e.g. the gold reconciliation) leaves
the bad table in place. Upgrade to write-audit-publish (build in a staging schema, test, then swap)
before anyone reads gold for decisions.
"""
import shutil
import subprocess
import sys
from pathlib import Path

from utils.paths import LAKE_ROOT, TARGET

from ingestion.bronze import run_bronze_data

DBT_PROJECT = Path(__file__).parent


def run_dbt():
    dbt = shutil.which("dbt", path=Path(sys.executable).parent) or "dbt"  # prefer the dbt installed next to this Python
    subprocess.run([dbt, "build", "--target", TARGET], cwd=DBT_PROJECT, check=True)


def run_all():
    print(f"=== Bronze: loading raw data (target {TARGET}, lake {LAKE_ROOT}) ===")
    run_bronze_data()
    print("=== dbt build: staging -> intermediate (silver) -> marts (gold), tests on Databricks ===")
    run_dbt()
    print("Pipeline finished: bronze -> silver -> gold.")


if __name__ == "__main__":
    run_all()
