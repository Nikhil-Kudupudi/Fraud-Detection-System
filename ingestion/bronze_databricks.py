import json
import logging
import sys
import time
from datetime import datetime, timezone

import pyspark.sql.functions as f

source_path = "s3://fraud-data-shared-bucket/source_delivery/"
bronze_table = "fraud_detection.bronze.raw_transactions"
runs_table = "fraud_detection.ops.pipeline_runs"


# Kept in this file: Databricks Python tasks don't always import utils/.
class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({"ts": self.formatTime(record), "level": record.levelname,
                           "msg": record.getMessage(), **getattr(record, "fields", {})})


h = logging.StreamHandler(sys.stdout)
h.setFormatter(JsonFormatter())
log = logging.getLogger("bronze")
log.addHandler(h)
log.setLevel(logging.INFO)
log.propagate = False  # avoid duplicate lines through Databricks' root handler

def arg(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else "manual"


ids = {"airflow_run_id": arg("--airflow_run_id"), "databricks_run_id": arg("--databricks_run_id")}
start, status, rows = time.time(), "success", 0
try:
    # 1. Read the client data
    incoming_df = spark.read.parquet(source_path)

    # 2. If the bronze table exists, keep only rows whose created_at is NOT in bronze
    if spark.catalog.tableExists(bronze_table):
        existing_keys = (
            spark.table(bronze_table)
            .select("created_at")
            .distinct()
        )
        new_rows_df = incoming_df.join(existing_keys, on="created_at", how="left_anti")
    else:
        # First run: table doesn't exist yet, so keep all rows
        new_rows_df = incoming_df

    # 3. Add ingested_at = current_date()
    new_rows_df = new_rows_df.withColumn("ingested_at", f.current_date())

    rows = new_rows_df.count()  # shortcut: one extra scan; cache new_rows_df or read numOutputRows from Delta history when deliveries get big

    # 4. Append the rows to the Unity Catalog bronze Delta table (no merge)
    (
        new_rows_df.write
        .format("delta")
        .partitionBy("ingested_at")
        .mode("append")
        .saveAsTable(bronze_table)
    )
    log.info("bronze loaded", extra={"fields": {**ids, "layer": "bronze", "rows": rows}})
except Exception:
    status = "failed"
    log.exception("bronze failed", extra={"fields": {**ids, "layer": "bronze"}})
    raise
finally:
    # A failed metrics write must not hide the real bronze error or fail a good load.
    try:
        spark.sql("CREATE SCHEMA IF NOT EXISTS fraud_detection.ops")
        spark.createDataFrame(
            [(ids["airflow_run_id"], ids["databricks_run_id"], "bronze", rows, round(time.time() - start, 1), status, datetime.now(timezone.utc))],
            "airflow_run_id string, databricks_run_id string, layer string, rows long, duration_s double, status string, logged_at timestamp",
        ).write.mode("append").saveAsTable(runs_table)
    except Exception:
        log.exception("pipeline_runs write failed", extra={"fields": {**ids, "layer": "bronze"}})
