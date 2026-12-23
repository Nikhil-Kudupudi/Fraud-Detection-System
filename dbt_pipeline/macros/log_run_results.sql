{# on-run-end: append one row per executed node (model, test, ...) to ops.dbt_results. #}
{% macro log_run_results(results) %}
  {% if execute and results %}
    insert into {{ target.database }}.ops.dbt_results values
    {% for r in results %}
      ('{{ invocation_id }}', '{{ var("airflow_run_id", "manual") }}', '{{ var("databricks_run_id", "manual") }}',
       '{{ r.node.name }}', '{{ r.node.resource_type }}',
       '{{ r.status }}', {{ r.failures or 0 }}, {{ r.execution_time or 0 }}, current_timestamp()){{ "," if not loop.last }}
    {% endfor %}
  {% endif %}
{% endmacro %}
