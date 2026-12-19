-- Silver (E2): one row per transaction with time, business and DQ fields. Nothing is dropped, only flagged.
-- Balance checks run on DECIMAL(18,2) from staging, so float rounding is not counted as a mismatch.
with transactions as (
    select * from {{ ref('stg_paysim__transactions') }}
)

select
    *,
    (step - 1) div 24 + 1 as sim_day,
    date_add(cast(created_at as date), cast((step - 1) div 24 as int)) as sim_date,  -- batch's created_at date = sim_day 1; disambiguates the repeating 1..31 cycle across batches
    mod(step, 24) as hour_of_day,
    mod(step, 24) between 0 and 6 as is_night,
    left(upper(trim(receiver_account_id)), 1) as dest_type,
    case
        when amount < 100 then '0-99'
        when amount < 1000 then '100-999'
        when amount < 10000 then '1000-9999'
        when amount < 100000 then '10000-99999'
        else '100000+'
    end as amount_band,
    amount = sender_balance_before_txn as drains_origin,
    max(amount) over (partition by (step - 1) div 24 + 1) as daily_cap_amount,
    amount = max(amount) over (partition by (step - 1) div 24 + 1) as is_daily_cap_amount,
    (sender_balance_before_txn - amount) != sender_balance_after_txn as orig_balance_error,
    (receiver_balance_before_txn + amount) != receiver_balance_after_txn as dest_balance_error,
    amount = 0 as dq_zero_amount,
    (sender_balance_before_txn - amount) != sender_balance_after_txn as dq_orig_balance_mismatch,
    left(upper(trim(receiver_account_id)), 1) = 'M'
        and (receiver_balance_before_txn != 0 or receiver_balance_after_txn != 0) as dq_merchant_no_balance
from transactions
