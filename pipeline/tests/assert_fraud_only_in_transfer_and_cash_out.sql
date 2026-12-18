-- T2.6: fraud only happens in TRANSFER and CASH_OUT
select distinct type
from {{ ref('int_transactions__enriched') }}
where is_fraud and type not in ('TRANSFER', 'CASH_OUT')
