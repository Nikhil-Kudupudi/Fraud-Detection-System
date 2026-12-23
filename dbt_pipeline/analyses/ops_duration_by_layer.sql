-- Dashboard chart: run duration per day by layer.
-- dbt rows sum per-model time; with threads > 1 that is compute time, not wall-clock time.
select date(logged_at) as day, layer, sum(duration_s) as duration_s
from fraud_detection.ops.pipeline_runs
group by 1, 2
union all
select date(logged_at) as day,
       case when node like 'stg\_%' or node like 'int\_%' then 'silver' else 'gold' end as layer,
       sum(duration_s) as duration_s
from fraud_detection.ops.dbt_results
where type = 'model'
group by 1, 2
order by 1, 2
