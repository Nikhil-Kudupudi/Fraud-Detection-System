-- T2.6: the original PaySim delivery has 8,213 fraud rows
select count(*) as fraud_rows
from {{ ref('int_transactions__enriched') }}
where is_fraud
having count(*) != 8213
