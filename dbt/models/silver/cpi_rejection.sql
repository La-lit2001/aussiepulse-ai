-- Rows that failed a check. Bronze still has the original line.

select
    file_id,
    bronze_row_id,
    reason,
    current_timestamp as built_at
from {{ ref('int_cpi_checked') }}
where reason is not null
