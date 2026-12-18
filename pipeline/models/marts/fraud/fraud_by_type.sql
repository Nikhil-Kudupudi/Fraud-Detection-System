-- T3.1, grain: type. Q1, Q2, Q3
select
    type,
    count(*) as txn_count,
    sum(amount) as txn_value,
    count(*) filter (is_fraud) as fraud_count,
    sum(amount) filter (is_fraud) as fraud_value,
    count(*) filter (is_fraud) / count(*) as fraud_rate,
    sum(amount) filter (is_fraud) / sum(amount) as value_exposure_ratio
from {{ ref('int_transactions__enriched') }}
group by type
