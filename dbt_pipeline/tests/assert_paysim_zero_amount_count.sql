-- T2.6: the original PaySim delivery has 16 zero-amount rows (all fraud, flagged not dropped)
select count(*) as zero_amount_rows
from {{ ref('int_transactions__enriched') }}
where dq_zero_amount
having count(*) != 16
