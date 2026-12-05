import duckdb

def load_silver_transactions():
    duckdb.sql("""
        CREATE OR REPLACE TABLE silver_transactions AS
        SELECT * FROM read_parquet('lake/silver/transactions/*/*.parquet', hive_partitioning=true)
    """)


# T3.1 — gold.fraud_by_type (grain: type) — Q1, Q2, Q3
def build_fraud_by_type():
    duckdb.sql("""
        CREATE OR REPLACE TABLE gold_fraud_by_type AS
        SELECT
            type,
            COUNT(*) AS txn_count,
            SUM(amount) AS txn_value,
            COUNT(*) FILTER (is_fraud) AS fraud_count,
            SUM(amount) FILTER (is_fraud) AS fraud_value,
            COUNT(*) FILTER (is_fraud) / COUNT(*) AS fraud_rate,
            SUM(amount) FILTER (is_fraud) / SUM(amount) AS value_exposure_ratio
        FROM silver_transactions
        GROUP BY type
    """)


# T3.2 — gold.kpi_daily (grain: sim_day x type) — Q4
def build_kpi_daily():
    duckdb.sql("""
        CREATE OR REPLACE TABLE gold_kpi_daily AS
        SELECT
            sim_day,
            sim_day > 17 AS is_post_day17,
            type,
            count(*) AS txn_count,
            sum(amount) AS txn_value,
            count(*) FILTER (is_fraud) AS fraud_count,
            IFNULL(sum(amount) FILTER (is_fraud), 0) AS fraud_value,
            count(*) FILTER (is_fraud) / count(*) AS fraud_rate
        FROM silver_transactions
        GROUP BY sim_day, type
        ORDER BY sim_day
    """)


# T3.3 — gold.kpi_hourly_risk (grain: hour_of_day), fraud rate per hour — Q5
def build_kpi_hourly_risk():
    duckdb.sql("""
        CREATE OR REPLACE TABLE gold_kpi_hourly_risk AS
        SELECT
            hour_of_day,
            count(*) AS txn_count,
            count(*) FILTER (is_fraud) AS fraud_count,
            count(*) FILTER (is_fraud) / count(*) AS fraud_rate
        FROM silver_transactions
        GROUP BY hour_of_day
        ORDER BY hour_of_day
    """)


# T3.4 — Q6: Are fraud transactions typically bigger or smaller than legit ones,
#         and within each amount range, how many sit exactly at PaySim's known
#         10,000,000 cap?
def build_amount_band_profile():
    duckdb.sql("""
        CREATE OR REPLACE TABLE gold_amount_band_profile AS
        SELECT
            amount_band,
            is_fraud,
            count(*) AS txn_count,
            sum(amount) AS txn_value,
            count(*) FILTER (amount = 10000000) AS at_cap_count
        FROM silver_transactions
        GROUP BY amount_band, is_fraud
        ORDER BY amount_band
    """)


# T3.5 — Q7: Of all the fraud, what share follows each known pattern —
#         draining the victim's account completely, or hitting the 10M cap?
#         (pair-matching TRANSFER<->CASH_OUT is a separate join task, Q15/LATER — not included here)
def build_fraud_patterns():
    duckdb.sql("""
        CREATE OR REPLACE TABLE gold_fraud_patterns AS
        WITH fraud_trans AS (
            SELECT *
            FROM silver_transactions
            WHERE is_fraud
        ),
        totals AS (
            SELECT count(*) AS fraud_total FROM fraud_trans
        )
        SELECT
            count(*) AS fraud_total,
            count(*) FILTER (drains_origin) AS drains_origin_count,
            count(*) FILTER (drains_origin) / (SELECT fraud_total FROM totals) AS drains_origin_share,
            count(*) FILTER (amount = 10000000) AS at_cap_count,
            count(*) FILTER (amount = 10000000) / (SELECT fraud_total FROM totals) AS at_cap_share
        FROM fraud_trans
    """)


# T3.6 — Q8, Q9, Q10: How well does each detection rule actually work?
#         For the existing isFlaggedFraud rule, the documented TRANSFER > 200k rule,
#         and 2-3 candidate rules of your own (e.g. TRANSFER/CASH_OUT + night hours,
#         + amount band) — how many true frauds does each one catch (TP), how many
#         false alarms does it raise (FP), how much fraud does it miss (FN), and
#         what's the precision/recall/alert-volume tradeoff for each?
RULES = {
    "existing_flag": "is_flagged",
    "transfer_over_200k": "type = 'TRANSFER' AND amount > 200000",
    "risky_type_night": "type IN ('TRANSFER', 'CASH_OUT') AND is_night",
    "risky_type_over_100k": "type IN ('TRANSFER', 'CASH_OUT') AND amount >= 100000",
}


def build_rule_performance():
    union = " UNION ALL ".join(
        f"""
        SELECT
            '{name}' AS rule_name,
            COUNT(*) AS total_txns,
            COUNT(*) FILTER (is_fraud AND ({rule})) AS TP,
            COUNT(*) FILTER (NOT is_fraud AND ({rule})) AS FP,
            COUNT(*) FILTER (is_fraud AND NOT ({rule})) AS FN,
            COUNT(*) FILTER (NOT is_fraud AND NOT ({rule})) AS TN,
            IFNULL(SUM(amount) FILTER (is_fraud AND ({rule})), 0) AS fraud_value_caught,
            IFNULL(SUM(amount) FILTER (is_fraud AND NOT ({rule})), 0) AS fraud_value_missed
        FROM silver_transactions"""
        for name, rule in RULES.items()
    )
    duckdb.sql(f"""
        CREATE OR REPLACE TABLE gold_rule_performance AS
        SELECT *,
            TP / NULLIF(TP + FP, 0) AS precision,
            TP / NULLIF(TP + FN, 0) AS recall,
            TP + FP AS alert_count
        FROM ({union})
    """)


# T3.7 — Q12, Q13: How trustworthy is the data itself? For each DQ check
#         (zero amounts, balance-mismatch, merchant-with-a-balance), how many
#         rows failed it and what % of the table does that represent — and
#         separately, did every bronze row actually make it into silver?
def build_dq_scorecard():
    duckdb.sql("""
        CREATE OR REPLACE TABLE gold_dq_scorecard AS
        SELECT
            (SELECT count(*) FROM read_parquet('lake/bronze/transactions/', hive_partitioning=true)) AS bronze_rows,
            count(*) AS silver_rows,
            (SELECT count(*) FROM read_parquet('lake/bronze/transactions/', hive_partitioning=true)) - count(*) AS rows_missing_in_silver,
            count(*) AS total_txns,
            count(*) FILTER (dq_zero_amount OR dq_orig_balance_mismatch OR dq_merchant_no_balance) AS flagged_any_count,
            count(*) FILTER (amount = 0) AS zero_amount_count,
            count(*) FILTER (amount = 0) / count(*) AS zero_amount_share,
            count(*) FILTER (dq_orig_balance_mismatch) AS orig_balance_mismatch_count,
            count(*) FILTER (dq_orig_balance_mismatch) / count(*) AS orig_balance_mismatch_share,
            count(*) FILTER (dq_merchant_no_balance) AS merchant_no_balance_count,
            count(*) FILTER (dq_merchant_no_balance) / count(*) AS merchant_no_balance_share
        FROM silver_transactions
    """)


# T3.8 — tests: reconcile gold totals back to silver (fraud count, total amount)
def test_gold_tables():
    silver_fraud_count = duckdb.sql(
        "SELECT COUNT(*) FROM silver_transactions WHERE is_fraud"
    ).fetchall()[0][0]
    gold_fraud_count = duckdb.sql(
        "SELECT SUM(fraud_count) FROM gold_fraud_by_type"
    ).fetchall()[0][0]
    assert gold_fraud_count == silver_fraud_count, (
        f"gold_fraud_by_type fraud_count sums to {gold_fraud_count}, "
        f"silver has {silver_fraud_count}"
    )

    silver_txn_value = duckdb.sql(
        "SELECT SUM(amount) FROM silver_transactions"
    ).fetchall()[0][0]
    gold_txn_value = duckdb.sql(
        "SELECT SUM(txn_value) FROM gold_fraud_by_type"
    ).fetchall()[0][0]
    assert gold_txn_value == silver_txn_value, (
        f"gold_fraud_by_type txn_value sums to {gold_txn_value}, "
        f"silver has {silver_txn_value}"
    )


GOLD_TABLES = [
    "gold_fraud_by_type",
    "gold_kpi_daily",
    "gold_kpi_hourly_risk",
    "gold_amount_band_profile",
    "gold_fraud_patterns",
    "gold_rule_performance",
    "gold_dq_scorecard",
]


def write_gold_tables():
    for table in GOLD_TABLES:
        duckdb.sql(f"COPY {table} TO 'lake/gold/{table}.parquet' (FORMAT PARQUET)")


def run_gold_pipeline():
    load_silver_transactions()
    build_fraud_by_type()
    build_kpi_daily()
    build_kpi_hourly_risk()
    build_amount_band_profile()
    build_fraud_patterns()
    build_rule_performance()
    build_dq_scorecard()
    test_gold_tables()
    write_gold_tables()
    print("Gold pipeline completed successfully.")

if __name__ == "__main__":
    run_gold_pipeline()
