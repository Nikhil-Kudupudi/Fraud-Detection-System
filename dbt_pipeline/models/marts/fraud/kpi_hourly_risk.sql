-- T3.3, grain: hour_of_day, fraud rate per hour. Q5
select
    hour_of_day,
    count(*) as txn_count,
    count(*) filter (where is_fraud) as fraud_count,
    count(*) filter (where is_fraud) / count(*) as fraud_rate
from {{ ref('int_transactions__enriched') }}
group by hour_of_day
order by hour_of_day
