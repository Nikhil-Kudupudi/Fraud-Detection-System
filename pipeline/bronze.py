import duckdb

def run_bronze_data():

    duckdb.sql("""
        CREATE OR REPLACE TABLE fraud_data AS
        SELECT *,
            row_number() OVER () AS _row_num,
            'dataset.csv' AS _source_file,
            strftime(current_timestamp, '%Y-%m-%d') AS ingested_at_source
        FROM read_csv('./paysim_data/dataset.csv')
    """)

    duckdb.sql("COPY fraud_data TO 'lake/bronze/transactions' (FORMAT PARQUET, PARTITION_BY (ingested_at_source,type, isFraud),  OVERWRITE)")

    return duckdb.sql("SELECT count(*) AS total_records, ingested_at_source, (select count(*) from  read_csv('./paysim_data/dataset.csv')) as actual_rows FROM fraud_data GROUP BY ingested_at_source").fetchall()

if __name__ == "__main__":
    result = run_bronze_data()
    print(result)


