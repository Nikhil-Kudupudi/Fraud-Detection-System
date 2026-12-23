-- Dashboard chart: bronze rows loaded per day.
select date(logged_at) as day, sum(`rows`) as rows_loaded
from fraud_detection.ops.pipeline_runs
where layer = 'bronze' and status = 'success'
group by 1
order by 1
