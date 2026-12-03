{#
    Functions that exist in DuckDB but not in BigQuery (or are spelled differently).
    adapter.dispatch picks <adapter>__<name> for the warehouse you're running on,
    falling back to default__<name>. Models call median(...), never the raw SQL.
#}

{% macro median(column) -%}
    {{ return(adapter.dispatch('median')(column)) }}
{%- endmacro %}
{% macro default__median(column) -%} median({{ column }}) {%- endmacro %}
{% macro bigquery__median(column) -%} approx_quantiles({{ column }}, 2)[offset(1)] {%- endmacro %}

{% macro most_common(column) -%}
    {{ return(adapter.dispatch('most_common')(column)) }}
{%- endmacro %}
{% macro default__most_common(column) -%} mode({{ column }}) {%- endmacro %}
{% macro bigquery__most_common(column) -%} approx_top_count({{ column }}, 1)[offset(0)].value {%- endmacro %}

{# Value of `column` on the row where `by` is largest. #}
{% macro arg_max(column, by) -%}
    {{ return(adapter.dispatch('arg_max')(column, by)) }}
{%- endmacro %}
{% macro default__arg_max(column, by) -%} arg_max({{ column }}, {{ by }}) {%- endmacro %}
{% macro bigquery__arg_max(column, by) -%} array_agg({{ column }} order by {{ by }} desc limit 1)[offset(0)] {%- endmacro %}

{# Money type. BigQuery refuses sizes inside CAST ("Parameterized types are not allowed"). #}
{% macro type_money() -%}
    {{ return(adapter.dispatch('type_money')()) }}
{%- endmacro %}
{% macro default__type_money() -%} decimal(12, 2) {%- endmacro %}
{% macro bigquery__type_money() -%} numeric {%- endmacro %}