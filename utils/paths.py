"""Where the project reads and writes data. One place to change when storage moves."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DELIVERY_S3 = "s3://fraud-data-shared-bucket/source_delivery"

# Client deliveries go to S3. Set PAYSIM_DATA_DIR (e.g. paysim_data) to write locally instead.
OUT_DIR = os.environ.get("PAYSIM_DATA_DIR", SOURCE_DELIVERY_S3)

# Pipeline lake, one bucket, both targets in S3. Client data is read from source_delivery.
# DBT_TARGET picks the target (dbt reads the same variable). dev lives under /dev so it never overwrites prod.
TARGET = os.environ.get("DBT_TARGET", "dev")
assert TARGET in ("dev", "prod"), f"DBT_TARGET must be dev or prod, got {TARGET!r}"
PIPELINE_BUCKET = "s3://fraud-detection-pipeline-nikhil"
LAKE_ROOT = PIPELINE_BUCKET if TARGET == "prod" else f"{PIPELINE_BUCKET}/dev"  # same rule in dbt_pipeline/macros/lake_root.sql
SOURCE_GLOB = f"{SOURCE_DELIVERY_S3}/created_at=*/*.parquet"
BRONZE_DIR = f"{LAKE_ROOT}/bronze"
SILVER_DIR = f"{LAKE_ROOT}/silver"
GOLD_DIR = f"{LAKE_ROOT}/gold"
