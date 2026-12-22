import pendulum
from airflow import DAG
from airflow.providers.databricks.operators.databricks import DatabricksSubmitRunOperator

default_args = {
  'owner': 'airflow'
}
with DAG('etl_dag',
    default_args=default_args,
    start_date=pendulum.datetime(2024, 6, 1, tz="UTC"),
    catchup=False,  # otherwise Airflow backfills one Databricks run per day since 2024-06-01
) as dag:
    bronze = DatabricksSubmitRunOperator(
        task_id = "bronze_ingestion",
        databricks_conn_id = "databricks_default",
        environments=[
        {
            "environment_key": "default_python",
            "spec": {
                "environment_version": "4",  # Standard Serverless Python environment (or "5" for latest)
                # Optional: add pip packages if your script needs them
                # "dependencies": ["requests==2.32.3"],
            },
        }
    ],
        # Job cluster: created for this run, terminated after. Use one of these two, not both.
         tasks=[
        {
            "task_key": "my_serverless_task",
            "environment_key": "default_python", 
            "spark_python_task": {
                "python_file": "/Users/nikhilkudupudi@gmail.com/Fraud-Detection-System/ingestion/bronze_databricks.py",
            },
            # Notice: NO 'new_cluster' or 'existing_cluster_id' needed!
        }
    ],
    )
# "parameters": ["--env", "prod"],  # Optional CLI args