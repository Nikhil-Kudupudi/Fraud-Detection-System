-- T2.6: silver keeps every bronze row (nothing dropped, only flagged). Returns a row on mismatch.
with counts as (
    select
        (select count(*) from {{ source('paysim', 'bronze_transactions') }}) as bronze_rows,
        (select count(*) from {{ ref('int_transactions__enriched') }}) as silver_rows
)

select * from counts where bronze_rows != silver_rows
