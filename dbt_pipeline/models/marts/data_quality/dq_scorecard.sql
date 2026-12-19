-- T3.7, single row. Q12, Q13: how many rows failed each DQ check and what share of the table,
-- and did every bronze row make it into silver?
with bronze as (
    select count(*) as bronze_rows from {{ source('paysim', 'raw_transactions') }}
)

select
    (select bronze_rows from bronze) as bronze_rows,
    count(*) as silver_rows,
    (select bronze_rows from bronze) - count(*) as rows_missing_in_silver,
    count(*) as total_txns,
    count(*) filter (where dq_zero_amount or dq_orig_balance_mismatch or dq_merchant_no_balance) as flagged_any_count,
    count(*) filter (where amount = 0) as zero_amount_count,
    count(*) filter (where amount = 0) / count(*) as zero_amount_share,
    count(*) filter (where dq_orig_balance_mismatch) as orig_balance_mismatch_count,
    count(*) filter (where dq_orig_balance_mismatch) / count(*) as orig_balance_mismatch_share,
    count(*) filter (where dq_merchant_no_balance) as merchant_no_balance_count,
    count(*) filter (where dq_merchant_no_balance) / count(*) as merchant_no_balance_share
from {{ ref('int_transactions__enriched') }}
