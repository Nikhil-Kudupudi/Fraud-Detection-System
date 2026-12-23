import os

import pendulum
from airflow import DAG
from airflow.providers.databricks.operators.databricks import (
    DatabricksSubmitRunOperator,
)

WAREHOUSE_ID = os.environ["DATABRICKS_WAREHOUSE_ID"]  # from .env via docker-compose env_file

# Both run ids go to every layer: airflow_run_id joins bronze/silver/gold and survives retries;
# databricks_run_id links to the run page. raw stops Airflow's Jinja so Databricks fills in {{job.run_id}}.
AIRFLOW_RUN_ID = "{{ run_id }}"
DATABRICKS_RUN_ID = "{% raw %}{{job.run_id}}{% endraw %}"
DBT_VARS = f"--vars '{{\"airflow_run_id\": \"{AIRFLOW_RUN_ID}\", \"databricks_run_id\": \"{DATABRICKS_RUN_ID}\"}}'"

default_args = {"owner": "airflow"}
with (
    DAG(
        "etl_dag",
        default_args=default_args,
        schedule="@daily",
        start_date=pendulum.datetime(2024, 6, 1, tz="UTC"),
        catchup=False,  # otherwise Airflow backfills one Databricks run per day since 2024-06-01
    ) as dag
):
    bronze = DatabricksSubmitRunOperator(
        task_id="bronze_ingestion",
        databricks_conn_id="databricks_default",
        environments=[
            {
                "environment_key": "default_python",
                "spec": {
                    "environment_version": "4",  # Standard Serverless Python environment (or "5" for latest)
                    # Optional: add pip packages if your script needs them
                      "dependencies": ["dbt-databricks"]
                },
            }
        ],
        tasks=[
            {
                "task_key": "bronze",
                "environment_key": "default_python",
                "spark_python_task": {
                    "python_file": "/Users/nikhilkudupudi@gmail.com/Fraud-Detection-System/ingestion/bronze_databricks.py",
                    "parameters": ["--airflow_run_id", AIRFLOW_RUN_ID, "--databricks_run_id", DATABRICKS_RUN_ID],
                },
                # Notice: NO 'new_cluster' or 'existing_cluster_id' needed!
            },
            {
                "task_key": "silver",
                "environment_key": "default_python",
                "depends_on": [{"task_key": "bronze"}],
                "dbt_task": {
                    "project_directory": "/Users/nikhilkudupudi@gmail.com/Fraud-Detection-System/dbt_pipeline",
                    "commands": [
                        "dbt deps",
                        f"dbt build --select staging intermediate --indirect-selection cautious {DBT_VARS}",
                    ],
                    "warehouse_id": WAREHOUSE_ID,
                    "catalog": "fraud_detection",
                    "schema": "silver",
                },
                 },
             {
                "task_key": "gold",
                "environment_key": "default_python",
                "depends_on": [{"task_key": "silver"}],
                "dbt_task": {
                    "project_directory": "/Users/nikhilkudupudi@gmail.com/Fraud-Detection-System/dbt_pipeline",
                    "commands": [
                        "dbt deps",
                        f"dbt build --select marts {DBT_VARS}",
                    ],
                    "warehouse_id": WAREHOUSE_ID,
                    "catalog": "fraud_detection",
                    "schema": "gold",
                },
                # Notice: NO 'new_cluster' or 'existing_cluster_id' needed!
             }

        ],
    )

