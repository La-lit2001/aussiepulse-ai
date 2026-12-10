-- Wage rows that failed a check. They stay in bronze.wpi_row.

select
    file_id,
    bronze_row_id,
    reason,
    current_timestamp as built_at
from {{ ref('int_wpi_checked') }}
where reason is not null
