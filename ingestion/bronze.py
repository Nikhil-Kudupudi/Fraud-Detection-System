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


if __name__ == "__main__":
    print(run_bronze_data())
