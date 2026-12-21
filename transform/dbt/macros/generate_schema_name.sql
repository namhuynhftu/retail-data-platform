{#
    Use the custom schema name verbatim so the medallion tiers materialize as
    exactly `silver` and `gold` (not the dbt default `<target>_<custom>`).
    Models without a +schema fall back to the target schema.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
