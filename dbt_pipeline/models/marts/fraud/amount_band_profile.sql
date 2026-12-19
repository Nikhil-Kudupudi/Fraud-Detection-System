-- T3.4, grain: amount_band x is_fraud. Q6: are fraud transactions bigger or smaller than legit ones,
-- and within each band, how many sit exactly at PaySim's 10,000,000 cap?
select
    amount_band,
    is_fraud,
    count(*) as txn_count,
    sum(amount) as txn_value,
    count(*) filter (where amount = 10000000) as at_cap_count
from {{ ref('int_transactions__enriched') }}
group by amount_band, is_fraud
order by amount_band
