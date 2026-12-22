-- 1:1 with bronze: snake_case names and final types only. Business logic belongs in intermediate.
with source as (
    select * from {{ source('paysim', 'raw_transactions') }}
)

select
    -- PaySim has no natural id: hash the fields that identify a transaction (labels excluded so a relabel keeps the id)
    sha2(concat_ws('||', step, type, amount, nameOrig, oldbalanceOrg, newbalanceOrig,
                   nameDest, oldbalanceDest, newbalanceDest, created_at), 256) as txn_id,
    cast(amount as decimal(18, 2)) as amount,
    cast(oldbalanceOrg as decimal(18, 2)) as sender_balance_before_txn,
    cast(newbalanceOrig as decimal(18, 2)) as sender_balance_after_txn,
    cast(oldbalanceDest as decimal(18, 2)) as receiver_balance_before_txn,
    cast(newbalanceDest as decimal(18, 2)) as receiver_balance_after_txn,
    nameOrig as sender_account_id,
    nameDest as receiver_account_id,
    cast(isFraud as boolean) as is_fraud,
    cast(isFlaggedFraud as boolean) as is_flagged,
    * except (amount, oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest, nameOrig, nameDest, isFraud, isFlaggedFraud)
from source
