{#
  on-run-end hook. dbt runs in memory (no local DuckDB file), so this export is the only thing that persists.
  Publishes only if every node in the run succeeded or passed, so a failing test never publishes bad tables.
  gold tables -> <lake>/gold/<model>.parquet, silver tables -> <lake>/silver/sim_day=N/data0.parquet.
#}
{% macro export_to_lake(results) %}
    {% if execute %}
        {% set failed = results | rejectattr('status', 'in', ['success', 'pass']) | list %}
        {% if failed | length > 0 %}
            {{ log('Export skipped: ' ~ (failed | length) ~ ' node(s) failed or were skipped', info=true) }}
        {% else %}
            {% for r in results %}
                {% if r.node.resource_type == 'model' and r.node.config.materialized == 'table' %}
                    {% set relation = r.node.schema ~ '.' ~ r.node.name %}
                    {% if r.node.schema == 'gold' %}
                        {% do run_query("COPY " ~ relation ~ " TO '" ~ lake_root() ~ "/gold/" ~ r.node.name ~ ".parquet' (FORMAT parquet)") %}
                    {% elif r.node.schema == 'silver' %}
                        {# shortcut: fixed file names overwrite each partition, but a sim_day missing from this run keeps its old file; add a prefix cleanup when partitions can disappear #}
                        {% do run_query("COPY " ~ relation ~ " TO '" ~ lake_root() ~ "/silver' (FORMAT parquet, PARTITION_BY (sim_day), FILENAME_PATTERN 'data', OVERWRITE_OR_IGNORE)") %}
                    {% endif %}
                    {{ log('Exported ' ~ relation ~ ' to ' ~ lake_root(), info=true) }}
                {% endif %}
            {% endfor %}
        {% endif %}
    {% endif %}
{% endmacro %}
