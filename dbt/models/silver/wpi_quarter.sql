-- One checked wage index per quarter. This table is not silver.cpi_month.

select
    row_number() over (
        order by file_id, time_period, region, index_name, frequency
    ) as quarter_id,
    file_id,
    bronze_row_id,
    time_period,
    make_date(
        left(time_period, 4)::integer,
        case substring(time_period from 6 for 1)
            when '1' then 1
            when '2' then 4
            when '3' then 7
            else 10
        end,
        1
    ) as quarter_start,
    obs_value::numeric(12, 4) as index_value,
    region,
    index_name,
    frequency,
    current_timestamp as built_at
from {{ ref('int_wpi_checked') }}
where reason is null
