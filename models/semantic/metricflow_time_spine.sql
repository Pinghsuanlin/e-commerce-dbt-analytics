-- Grain: one row per calendar day.
-- MetricFlow needs a table of every day so it can group metrics by day, week,
-- month or year, including days with no orders. Covers the Olist window with margin.
{{ config(materialized='table') }}

with days as (

    {{ dbt.date_spine(
        datepart="day",
        start_date="cast('2016-01-01' as date)",
        end_date="cast('2019-01-01' as date)"
    ) }}

)

select cast(date_day as date) as date_day
from days