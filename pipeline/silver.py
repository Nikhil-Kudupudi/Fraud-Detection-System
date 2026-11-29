# T2.1 — rename & type
# txn_id from _row_num
# correct types: ints stay ints, amount → DECIMAL(18,2), flags → BOOLEAN

# T2.2 — time fields
# sim_day = (step-1)//24 + 1
# hour_of_day = step % 24
# is_night (hour 00–06)
# is_post_day17 (artifact marker — your EDA presumably found something odd past day 17)

import duckdb

def build_silver_transactions():
    duckdb.sql("""
        CREATE OR REPLACE TABLE silver_transactions AS
        SELECT
            _row_num AS txn_id,
            CAST(oldbalanceOrg AS DECIMAL(18,2)) AS sender_balance_before_txn,
            CAST(newbalanceOrig AS DECIMAL(18,2)) AS sender_balance_after_txn,
            CAST(oldbalanceDest AS DECIMAL(18,2)) AS receiver_balance_before_txn,
            CAST(newbalanceDest AS DECIMAL(18,2)) AS receiver_balance_after_txn,
            nameOrig AS sender_account_id,
            nameDest AS receiver_account_id,
            isFraud AS is_fraud,
            CAST(isFlaggedFraud AS BOOLEAN) AS is_flagged,
            (step - 1) // 24 + 1 AS sim_day,
            MOD(step, 24) AS hour_of_day,
            MOD(step, 24) BETWEEN 0 AND 6 AS is_night,
            * EXCLUDE (_row_num, oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest, nameOrig, nameDest, isFraud, isFlaggedFraud)
        FROM fraud_data
    """)

    return duckdb.sql("SELECT * FROM silver_transactions LIMIT 5").fetchall()

# T2.3 — business fields

# dest_type (C/M, derived from first letter of nameDest)
# amount_band (some bucketing of amount — needs a decision on bucket edges)
# drains_origin (amount equals origin balance exactly)
# is_cap_amount (amount = 10,000,000)
# orig_balance_error, dest_balance_error (balance math doesn't reconcile)
# T2.4 — DQ flags + dq_results table

# dq_zero_amount, dq_orig_balance_mismatch, dq_merchant_no_balance
# separate silver.dq_results table: check name, rows failed, % failed, timestamp
# T2.5 — write silver.transactions, partitioned by sim_day

# T2.6 — tests: silver count = bronze count (6,362,620); is_fraud total = 8,213; fraud only in TRANSFER/CASH_OUT; no null txn_id; 16 dq_zero_amount rows