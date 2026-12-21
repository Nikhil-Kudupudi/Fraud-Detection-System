"""Where the project reads and writes data. One place to change when storage moves."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DELIVERY_S3 = "s3://fraud-data-shared-bucket/source_delivery"

# Client deliveries go to S3. Set PAYSIM_DATA_DIR (e.g. paysim_data) to write locally instead.
OUT_DIR = os.environ.get("PAYSIM_DATA_DIR", SOURCE_DELIVERY_S3)

# DBT_TARGET picks the target (dbt reads the same variable).
# shortcut: dev only. The Databricks profile has no prod output and silver/gold schemas are shared,
# so a prod run would write bronze then fail in dbt. Add prod with its own catalog before enabling it.
TARGET = os.environ.get("DBT_TARGET", "dev")
assert TARGET == "dev", f"only DBT_TARGET=dev is supported, got {TARGET!r}"
PIPELINE_BUCKET = "s3://fraud-detection-pipeline-nikhil"
LAKE_ROOT = f"{PIPELINE_BUCKET}/dev"
SOURCE_GLOB = f"{SOURCE_DELIVERY_S3}/created_at=*/*.parquet"
BRONZE_DIR = f"{LAKE_ROOT}/bronze"  # Databricks source fraud_detection.bronze.raw_transactions reads this path
