import pyspark.sql.functions as f

source_path = "s3://fraud-data-shared-bucket/source_delivery/"
bronze_table = "fraud_detection.bronze.raw_transactions"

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

# 4. Append the rows to the Unity Catalog bronze Delta table (no merge)
(
    new_rows_df.write
    .format("delta")
    .partitionBy("ingested_at", "type", "isFraud")
    .mode("append")
    .saveAsTable(bronze_table)
)