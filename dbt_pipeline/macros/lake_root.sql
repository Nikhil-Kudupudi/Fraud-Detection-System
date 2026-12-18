{# The S3 lake for the current target: prod = bucket root, dev = /dev prefix. Same rule as utils/paths.py (Python side). #}
{% macro lake_root() -%}
    s3://fraud-detection-pipeline-nikhil{{ '' if target.name == 'prod' else '/dev' }}
{%- endmacro %}
