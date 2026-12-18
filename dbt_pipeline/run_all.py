"""Orchestration: bronze ingestion (Python), then `dbt build` (models + tests).

dbt runs in memory and its on-run-end hook (macros/export_to_lake.sql) writes silver and gold to S3,
only if every model and test passed. Nothing is stored locally.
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
    subprocess.run([dbt, "build", "--target", TARGET, "--profiles-dir", "."], cwd=DBT_PROJECT, check=True)


def run_all():
    print(f"=== Bronze: loading raw data (target {TARGET}, lake {LAKE_ROOT}) ===")
    run_bronze_data()
    print("=== dbt build: staging -> intermediate (silver) -> marts (gold), tests, export to S3 ===")
    run_dbt()
    print("Pipeline finished: bronze -> silver -> gold.")


if __name__ == "__main__":
    run_all()
