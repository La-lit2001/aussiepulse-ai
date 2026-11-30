{{ config(
    post_hook="create index if not exists cpi_month_month_start_idx on {{ this }} (month_start)"
) }}

-- One checked price per month. The price is a number, on the first day of that month.

select
    row_number() over (
        order by file_id, time_period, region, index_name, frequency
    ) as month_id,
    file_id,
    bronze_row_id,
    time_period,
    to_date(time_period || '-01', 'YYYY-MM-DD') as month_start,
    obs_value::numeric(12, 4) as index_value,
    region,
    index_name,
    frequency,
    current_timestamp as built_at
from {{ ref('int_cpi_checked') }}
where reason is null
