from pathlib import Path

import duckdb

from utils.paths import BRONZE_DIR, SOURCE_GLOB

con = duckdb.connect()
con.execute((Path(__file__).parent / "00_init.sql").read_text())  # AWS secret + extensions

def run_bronze_data():
    con.execute(f"""
        CREATE OR REPLACE TABLE fraud_data AS
        SELECT * EXCLUDE (filename),
            row_number() OVER () AS _row_num,
            regexp_replace(filename, '.*[/\\\\]', '') AS _source_file,
            strftime(current_timestamp, '%Y-%m-%d') AS ingested_at_source
        FROM read_parquet('{SOURCE_GLOB}', filename = true, hive_partitioning = false)
    """)

    con.execute(f"""
        COPY (FROM fraud_data) TO '{BRONZE_DIR}'
        (FORMAT parquet, PARTITION_BY (ingested_at_source, type, isFraud), OVERWRITE_OR_IGNORE)
    """)

    return con.execute(f"SELECT count(*) AS total_records, ingested_at_source, (select count(*) from read_parquet('{SOURCE_GLOB}')) as actual_rows FROM fraud_data GROUP BY ingested_at_source").fetchall()

if __name__ == "__main__":
    result = run_bronze_data()
    print(result)
