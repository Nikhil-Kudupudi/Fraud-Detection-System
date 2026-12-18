-- 1:1 with bronze: snake_case names and final types only. Business logic belongs in intermediate.
with source as (
    select * from {{ source('paysim', 'bronze_transactions') }}
)

select
    _row_num as txn_id,
    cast(amount as decimal(18, 2)) as amount,
    cast(oldbalanceOrg as decimal(18, 2)) as sender_balance_before_txn,
    cast(newbalanceOrig as decimal(18, 2)) as sender_balance_after_txn,
    cast(oldbalanceDest as decimal(18, 2)) as receiver_balance_before_txn,
    cast(newbalanceDest as decimal(18, 2)) as receiver_balance_after_txn,
    nameOrig as sender_account_id,
    nameDest as receiver_account_id,
    isFraud as is_fraud,
    cast(isFlaggedFraud as boolean) as is_flagged,
    * exclude (_row_num, amount, oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest, nameOrig, nameDest, isFraud, isFlaggedFraud)
from source
