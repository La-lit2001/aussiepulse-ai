{{ config(
    post_hook="create index if not exists cpi_annual_change_month_start_idx on {{ this }} (month_start)"
) }}

-- Each checked month, and the same month one year earlier when that row exists.
-- Point change and percent change are rounded to 4 decimal places.
-- A month with no earlier year is kept. Its change columns stay empty.

with months as (
    select * from {{ ref('cpi_month') }}
)

select
    row_number() over (
        order by current_month.file_id, current_month.month_start, current_month.region
    ) as change_id,
    current_month.file_id,
    current_month.month_id as silver_month_id,
    current_month.time_period,
    current_month.month_start,
    current_month.region,
    current_month.index_name,
    current_month.frequency,
    current_month.index_value,
    previous_month.time_period as previous_time_period,
    previous_month.index_value as previous_index_value,
    case
        when previous_month.index_value is null then null
        else round(current_month.index_value - previous_month.index_value, 4)::numeric(12, 4)
    end as index_change,
    case
        when previous_month.index_value is null then null
        else round(
            ((current_month.index_value - previous_month.index_value) / previous_month.index_value) * 100,
            4
        )::numeric(10, 4)
    end as percent_change,
    current_timestamp as built_at
from months as current_month
left join months as previous_month
    on previous_month.file_id = current_month.file_id
    and previous_month.region = current_month.region
    and previous_month.index_name = current_month.index_name
    and previous_month.frequency = current_month.frequency
    and previous_month.month_start = (current_month.month_start - interval '1 year')::date
