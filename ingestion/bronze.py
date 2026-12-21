"""Bronze ingestion: copy delivery files that are not in bronze yet. Bronze's _source_file column is the record of what is loaded."""
from pathlib import Path

import duckdb

from utils.paths import BRONZE_DIR, SOURCE_GLOB


def run_bronze_data():
    con = duckdb.connect()
    con.execute((Path(__file__).parent / "00_init.sql").read_text())  # AWS secret + extensions

    source_files = [f for (f,) in con.execute(f"SELECT file FROM glob('{SOURCE_GLOB}')").fetchall()]
    loaded, last_row_num = set(), 0
    if con.execute(f"SELECT count(*) FROM glob('{BRONZE_DIR}/**/*.parquet')").fetchall()[0][0]:
        rows = con.execute(f"SELECT _source_file, max(_row_num) FROM read_parquet('{BRONZE_DIR}/**/*.parquet') GROUP BY 1").fetchall()
        loaded = {name for name, _ in rows}
        last_row_num = max(n for _, n in rows)

    # Match on the file name only: that is what _source_file stores (batch_<time>_<random>.parquet).
    new_files = [f for f in source_files if f.rsplit("/", 1)[-1] not in loaded]
    if not new_files:
        return {}

    con.execute(f"""
        CREATE OR REPLACE TABLE fraud_data AS
        SELECT * EXCLUDE (filename),
            {last_row_num} + row_number() OVER () AS _row_num,  -- continues from bronze, so txn_id never repeats across loads
            regexp_replace(filename, '.*[/\\\\]', '') AS _source_file,
            strftime(current_timestamp, '%Y-%m-%d') AS ingested_at_source
        FROM read_parquet(?, filename = true, hive_partitioning = false)
    """, [new_files])

    # shortcut: a crash mid-COPY leaves part of a file in bronze and the next run skips it; one run at a time (cron).
    # Fix with a write-then-commit step (or Delta/Auto Loader) when deliveries get big.
    con.execute(f"""
        COPY (FROM fraud_data) TO '{BRONZE_DIR}'
        (FORMAT parquet, PARTITION_BY (ingested_at_source, type, isFraud), APPEND, FILENAME_PATTERN 'part_{{uuid}}')
    """)

    return dict(con.execute("SELECT _source_file, count(*) FROM fraud_data GROUP BY 1").fetchall())


# ---------------------------------------------------------------------------------------------------------
# Porting this to PySpark: same 6 steps, what changes in each, and the traps.
# ---------------------------------------------------------------------------------------------------------
# 0. Decide where it runs first; it changes most steps below.
#    - Databricks job/notebook (recommended): `spark` already exists, S3 access comes from the workspace,
#      paths stay s3://, and you can write Delta (step 5b), which fixes the partial-write shortcut above.
#    - Local pyspark: needs Java 17+, the hadoop-aws jar matching your Hadoop version, and s3a:// paths:
#        spark = (SparkSession.builder
#                 .config("spark.jars.packages", "org.apache.hadoop:hadoop-aws:<your Hadoop version>")
#                 .config("spark.hadoop.fs.s3a.aws.credentials.provider", "<default AWS credentials chain class>")
#                 .getOrCreate())
#      Check pyspark supports this project's Python (3.14) before you start.
#      Locally the engine is not the bottleneck: the upload from the laptop is. Spark won't make that faster.
#
# 1. List source files  (now: glob() in DuckDB)
#      Spark has no cheap "list files" call. Use boto3 (list_objects_v2 paginator on the source prefix),
#      or dbutils.fs.ls on Databricks. Don't spark.read the source just to find file names: that scans data.
#
# 2. Read what bronze already holds  (now: max(_row_num), _source_file from read_parquet)
#      done = spark.read.parquet(BRONZE_DIR).groupBy("_source_file").agg(F.max("_row_num").alias("m")).collect()
#      - First run: the path doesn't exist yet and this raises AnalysisException. Catch it -> loaded = {}, last = 0.
#      - Spark discovers ingested_at_source=... folders as columns and guesses types (it becomes a date).
#      - Once bronze is a Delta table, read the table instead: spark.table("fraud_detection.bronze.raw_transactions").
#
# 3. Read only the new files  (now: read_parquet(?, filename = true))
#      df = spark.read.parquet(*new_files)
#      file name: F.col("_metadata.file_name")  (Spark 3.3+; input_file_name() is deprecated on Unity Catalog)
#      Source files have no partition folders in the list you pass, so created_at stays the column from the file.
#
# 4. Add lineage columns  (now: row_number() OVER (), regexp_replace, strftime)
#      ingested_at_source: F.date_format(F.current_timestamp(), "yyyy-MM-dd")
#      _row_num, the trap: F.row_number().over(Window.orderBy(...)) with no partitionBy moves EVERY row into
#      ONE task. Fine at 10k rows a day, a wall at a big backfill. Options:
#        - F.monotonically_increasing_id() + last + 1: unique and parallel, but with big gaps between partitions.
#        - rdd.zipWithIndex(): consecutive and parallel, but costs an extra pass.
#      txn_id only has to be unique and never reused, so gaps are acceptable.
#      Cache df (df.cache()) before step 5: Spark recomputes lazily, and step 6 must count the same rows.
#
# 5a. Write partitioned Parquet  (now: COPY ... PARTITION_BY, APPEND, part_{uuid})
#      (df.repartition("ingested_at_source", "type", "isFraud")   # one file per partition, not one per task
#         .write.mode("append")                                  # never "overwrite": that wipes bronze
#         .partitionBy("ingested_at_source", "type", "isFraud")
#         .parquet(BRONZE_DIR))
#      Spark already names files part-<n>-<uuid>, so appends never collide.
#      On plain S3, Spark's default commit "renames" = copies every file. Locally, set the S3A magic committer.
#
# 5b. Better: write Delta on Databricks instead of loose Parquet
#      df.write.format("delta").mode("append").partitionBy(...).saveAsTable("fraud_detection.bronze.raw_transactions")
#      Each append commits all or nothing, so a crash leaves no half file (removes the shortcut above).
#      The hand-made external table is replaced by this table; the dbt source doesn't change.
#      Next step after that: Auto Loader (spark.readStream.format("cloudFiles")) tracks loaded files itself,
#      which deletes steps 1-3.
#
# 6. Return counts per file  (now: GROUP BY _source_file)
#      {r["_source_file"]: r["count"] for r in df.groupBy("_source_file").count().collect()}
# ---------------------------------------------------------------------------------------------------------


if __name__ == "__main__":
    print(run_bronze_data())
