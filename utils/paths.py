"""Where the project reads and writes data. One place to change when storage moves."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DELIVERY_S3 = "s3://fraud-data-shared-bucket/source_delivery"

# Client deliveries go to S3. Set PAYSIM_DATA_DIR (e.g. paysim_data) to write locally instead.
OUT_DIR = os.environ.get("PAYSIM_DATA_DIR", SOURCE_DELIVERY_S3)
