# T2.1 — rename & type
# txn_id from _row_num
# correct types: ints stay ints, amount → DECIMAL(18,2), flags → BOOLEAN

# T2.2 — time fields
# sim_day = (step-1)//24 + 1
# hour_of_day = step % 24
# is_night (hour 00–06)
# is_post_day17 (artifact marker — your EDA presumably found something odd past day 17)
# T2.3 — business fields

# dest_type (C/M, derived from first letter of nameDest)
# amount_band (some bucketing of amount — needs a decision on bucket edges)
# drains_origin (amount equals origin balance exactly)
# orig_balance_error, dest_balance_error (balance math doesn't reconcile)
# daily_cap_amount / is_daily_cap_amount (max amount seen that sim_day — computed per-day, not a fixed constant, so it tracks how the cap moves across days)

# T2.4 — DQ flags + dq_results table

# dq_zero_amount, dq_orig_balance_mismatch, dq_merchant_no_balance
# separate silver.dq_results table: check name, rows failed, % failed, timestamp
# T2.5 — write silver.transactions, partitioned by sim_day

import duckdb

def build_silver_transactions():
    duckdb.sql("""
        CREATE OR REPLACE TABLE silver_transactions AS
        SELECT
            _row_num AS txn_id,
            CAST(amount AS DECIMAL(18,2)) AS amount,
            CAST(oldbalanceOrg AS DECIMAL(18,2)) AS sender_balance_before_txn,
            CAST(newbalanceOrig AS DECIMAL(18,2)) AS sender_balance_after_txn,
            CAST(oldbalanceDest AS DECIMAL(18,2)) AS receiver_balance_before_txn,
            CAST(newbalanceDest AS DECIMAL(18,2)) AS receiver_balance_after_txn,
            nameOrig AS sender_account_id,
            nameDest AS receiver_account_id,
            isFraud AS is_fraud,
            CAST(isFlaggedFraud AS BOOLEAN) AS is_flagged,
            (step - 1) // 24 + 1 AS sim_day,
            CAST(created_at AS DATE) + CAST((step - 1) // 24 AS INTEGER) AS sim_date,  -- batch's created_at date = sim_day 1; disambiguates the repeating 1..31 cycle across batches
            MOD(step, 24) AS hour_of_day,
            MOD(step, 24) BETWEEN 0 AND 6 AS is_night,
            LEFT(UPPER(TRIM(nameDest)), 1) AS dest_type,
            CASE
                WHEN amount < 100 THEN '0-99'
                WHEN amount < 1000 THEN '100-999'
                WHEN amount < 10000 THEN '1000-9999'
                WHEN amount < 100000 THEN '10000-99999'
                ELSE '100000+'
            END AS amount_band,
            amount = oldbalanceOrg AS drains_origin,
            MAX(amount) OVER (PARTITION BY (step - 1) // 24 + 1) AS daily_cap_amount,
            amount = MAX(amount) OVER (PARTITION BY (step - 1) // 24 + 1) AS is_daily_cap_amount,
            (oldbalanceOrg - amount) != newbalanceOrig AS orig_balance_error,
            (oldbalanceDest + amount) != newbalanceDest AS dest_balance_error,
            amount = 0 AS dq_zero_amount,
            (oldbalanceOrg - amount) != newbalanceOrig AS dq_orig_balance_mismatch,
            LEFT(UPPER(TRIM(nameDest)), 1) = 'M' AND (oldbalanceDest != 0 OR newbalanceDest != 0) AS dq_merchant_no_balance,
            * EXCLUDE (_row_num, amount, oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest, nameOrig, nameDest, isFraud, isFlaggedFraud)
        FROM read_parquet('lake/bronze/transactions/', hive_partitioning=true)
    """)

    return duckdb.sql("SELECT * FROM silver_transactions LIMIT 5")


# T2.6 — tests: silver count = bronze count (6,362,620); is_fraud total = 8,213; fraud only in TRANSFER/CASH_OUT; no null txn_id; 16 dq_zero_amount rows
def test_silver_transactions():
    result = duckdb.sql("SELECT COUNT(*) FROM silver_transactions").fetchall()[0][0]
    assert result == 6362620, f"Expected 6,362,620 rows, got {result}"

    fraud_count = duckdb.sql("SELECT COUNT(*) FROM silver_transactions WHERE is_fraud = TRUE").fetchall()[0][0]
    assert fraud_count == 8213, f"Expected 8,213 fraud rows, got {fraud_count}"

    fraud_types = duckdb.sql("SELECT DISTINCT type FROM silver_transactions WHERE is_fraud = TRUE").fetchall()
    assert set(fraud_types) == {('TRANSFER',), ('CASH_OUT',)}, f"Expected fraud only in TRANSFER/CASH_OUT, got {fraud_types}"

    null_txn_id_count = duckdb.sql("SELECT COUNT(*) FROM silver_transactions WHERE txn_id IS NULL").fetchall()[0][0]
    assert null_txn_id_count == 0, f"Expected no null txn_id, got {null_txn_id_count}"

    dq_zero_amount_count = duckdb.sql("SELECT COUNT(*) FROM silver_transactions WHERE dq_zero_amount = TRUE").fetchall()[0][0]
    assert dq_zero_amount_count == 16, f"Expected 16 dq_zero_amount rows, got {dq_zero_amount_count}"


def run_silver_pipeline():
    build_silver_transactions()
    test_silver_transactions()
    duckdb.sql("COPY silver_transactions TO 'lake/silver/transactions' (FORMAT PARQUET, PARTITION_BY (sim_day), OVERWRITE)")
    print("Silver pipeline completed successfully.")

if __name__ == "__main__":
    run_silver_pipeline()