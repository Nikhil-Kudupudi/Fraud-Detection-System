-- Alert query: trigger when problems > 0 (Databricks SQL alert, email destination).
-- Counts the last 26 h: bronze failed or loaded 0 rows, bronze did not run at all, or any dbt test failed.
select
    (select count(*) from fraud_detection.ops.pipeline_runs
     where layer = 'bronze' and logged_at > now() - interval 26 hours
       and (status = 'failed' or `rows` = 0))
  + (select case when count(*) = 0 then 1 else 0 end from fraud_detection.ops.pipeline_runs
     where layer = 'bronze' and logged_at > now() - interval 26 hours)
  + (select count(*) from fraud_detection.ops.dbt_results
     where type = 'test' and status in ('fail', 'error') and logged_at > now() - interval 26 hours)
  as problems
