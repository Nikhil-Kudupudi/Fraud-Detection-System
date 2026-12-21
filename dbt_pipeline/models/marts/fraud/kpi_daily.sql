-- T3.2, grain: sim_day x type. Q4
select
    sim_day,
    sim_day > 17 as is_post_day17,
    type,
    count(*) as txn_count,
    sum(amount) as txn_value,
    count(*) filter (where is_fraud) as fraud_count,
    ifnull(sum(amount) filter (where is_fraud), 0) as fraud_value,
    count(*) filter (where is_fraud) / count(*) as fraud_rate
from {{ ref('int_transactions__enriched') }}
group by sim_day, type
order by sim_day
