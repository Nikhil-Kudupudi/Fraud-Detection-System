-- T3.6, grain: rule_name. Q8, Q9, Q10: for each detection rule, frauds caught (TP), false alarms (FP),
-- fraud missed (FN), and the precision / recall / alert-volume tradeoff.
-- Add a rule: one boolean column in rules, plus its name in the UNPIVOT IN list.
with rules as (
    select
        is_fraud,
        amount,
        is_flagged as existing_flag,
        type = 'TRANSFER' and amount > 200000 as transfer_over_200k,
        type in ('TRANSFER', 'CASH_OUT') and is_night as risky_type_night,
        type in ('TRANSFER', 'CASH_OUT') and amount >= 100000 as risky_type_over_100k
    from {{ ref('int_transactions__enriched') }}
),

hits as (
    select * from rules
    unpivot include nulls (hit for rule_name in (existing_flag, transfer_over_200k, risky_type_night, risky_type_over_100k))
),

counts as (
    select
        rule_name,
        count(*) as total_txns,
        count(*) filter (where is_fraud and hit) as TP,
        count(*) filter (where not is_fraud and hit) as FP,
        count(*) filter (where is_fraud and not hit) as FN,
        count(*) filter (where not is_fraud and not hit) as TN,
        ifnull(sum(amount) filter (where is_fraud and hit), 0) as fraud_value_caught,
        ifnull(sum(amount) filter (where is_fraud and not hit), 0) as fraud_value_missed
    from hits
    group by rule_name
)

select
    *,
    TP / nullif(TP + FP, 0) as precision,
    TP / nullif(TP + FN, 0) as recall,
    TP + FP as alert_count
from counts
