-- T3.8: fraud_by_type totals reconcile back to silver (fraud count, total amount)
with gold as (
    select sum(fraud_count) as fraud_count, sum(txn_value) as txn_value
    from {{ ref('fraud_by_type') }}
),

silver as (
    select count(*) filter (where is_fraud) as fraud_count, sum(amount) as txn_value
    from {{ ref('int_transactions__enriched') }}
)

select gold.*, silver.fraud_count as silver_fraud_count, silver.txn_value as silver_txn_value
from gold, silver
where gold.fraud_count != silver.fraud_count or gold.txn_value != silver.txn_value
