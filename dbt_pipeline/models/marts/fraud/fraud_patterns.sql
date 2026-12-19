-- T3.5, single row. Q7: what share of fraud drains the victim's account, or hits the 10M cap?
-- (TRANSFER<->CASH_OUT pair matching is Q15, not included here)
with fraud_trans as (
    select * from {{ ref('int_transactions__enriched') }} where is_fraud
),

totals as (
    select count(*) as fraud_total from fraud_trans
)

select
    count(*) as fraud_total,
    count(*) filter (where drains_origin) as drains_origin_count,
    count(*) filter (where drains_origin) / (select fraud_total from totals) as drains_origin_share,
    count(*) filter (where amount = 10000000) as at_cap_count,
    count(*) filter (where amount = 10000000) / (select fraud_total from totals) as at_cap_share
from fraud_trans
