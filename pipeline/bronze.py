import duckdb

# first simulated batch; later runs will scan all partitions instead of one date
SOURCE_GLOB = './paysim_data/created_at=2026-12-02/*.parquet'

def run_bronze_data():

    duckdb.sql(f"""
        CREATE OR REPLACE TABLE fraud_data AS
        SELECT * EXCLUDE (filename),
            row_number() OVER () AS _row_num,
            regexp_replace(filename, '.*[/\\\\]', '') AS _source_file,
            strftime(current_timestamp, '%Y-%m-%d') AS ingested_at_source
        FROM read_parquet('{SOURCE_GLOB}', filename = true, hive_partitioning = false)
    """)

    duckdb.sql("COPY fraud_data TO 'lake/bronze/transactions' (FORMAT PARQUET, PARTITION_BY (ingested_at_source,type, isFraud),  OVERWRITE)")

    return duckdb.sql(f"SELECT count(*) AS total_records, ingested_at_source, (select count(*) from read_parquet('{SOURCE_GLOB}')) as actual_rows FROM fraud_data GROUP BY ingested_at_source").fetchall()

if __name__ == "__main__":
    result = run_bronze_data()
    print(result)
