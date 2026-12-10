-- Each wage quarter compared with the same quarter one year earlier.
-- 2025-Q4 is compared with 2024-Q4. This is not the CPI gold table.

with quarters as (
    select * from {{ ref('wpi_quarter') }}
)

select
    row_number() over (
        order by current_quarter.file_id, current_quarter.quarter_start
    ) as change_id,
    current_quarter.file_id,
    current_quarter.quarter_id,
    current_quarter.time_period,
    current_quarter.quarter_start,
    current_quarter.region,
    current_quarter.index_name,
    current_quarter.frequency,
    current_quarter.index_value,
    previous_quarter.time_period as previous_time_period,
    previous_quarter.index_value as previous_index_value,
    case
        when previous_quarter.index_value is null then null
        else round(current_quarter.index_value - previous_quarter.index_value, 4)::numeric(12, 4)
    end as index_change,
    case
        when previous_quarter.index_value is null then null
        else round(
            ((current_quarter.index_value - previous_quarter.index_value) / previous_quarter.index_value) * 100,
            4
        )::numeric(10, 4)
    end as percent_change,
    current_timestamp as built_at
from quarters as current_quarter
left join quarters as previous_quarter
    on previous_quarter.file_id = current_quarter.file_id
    and previous_quarter.region = current_quarter.region
    and previous_quarter.index_name = current_quarter.index_name
    and previous_quarter.frequency = current_quarter.frequency
    and previous_quarter.time_period = (
        (left(current_quarter.time_period, 4)::integer - 1)::text
        || substring(current_quarter.time_period from 5)
    )
