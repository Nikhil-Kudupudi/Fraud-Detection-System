-- Dashboard chart: failed or errored dbt tests per day.
select date(logged_at) as day, count(*) as failed_tests
from fraud_detection.ops.dbt_results
where type = 'test' and status in ('fail', 'error')
group by 1
order by 1
