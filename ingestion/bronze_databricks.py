import pyspark.sql.functions as f
from delta.tables import DeltaTable

source_path = "s3://fraud-data-shared-bucket/source_delivery/"
bronze_path = "s3://fraud-detection-pipeline-nikhil/bronze"

# 1. Read incoming client delivery and stamp ingestion metadata
incoming_df = (
    spark.read.parquet(source_path)
    .withColumn("ingested_at_source", f.current_timestamp())
    .withColumn("ingested_date", f.current_date())
    # Guard against duplicate created_at rows inside the same source batch
    .dropDuplicates(["created_at"])
)

# 2. If Delta table already exists at bronze_path, MERGE only new records.
#    Otherwise, initialize the Delta table on the first run.
if DeltaTable.isDeltaTable(spark, bronze_path):
    bronze_table = DeltaTable.forPath(spark, bronze_path)
    (
        bronze_table.alias("target")
        .merge(
            incoming_df.alias("source"),
            "target.created_at = source.created_at"
        )
        .whenNotMatchedInsertAll()
        .execute()
    )
else:
    (
        incoming_df.write
        .format("delta")
        .partitionBy("ingested_date", "type", "isFraud")
        .mode("overwrite")
        .save(bronze_path)
    )