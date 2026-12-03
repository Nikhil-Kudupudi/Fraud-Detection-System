-- T3.1 — gold.fraud_by_type (grain: type) — Q1, Q2, Q3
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
GROUP BY type;