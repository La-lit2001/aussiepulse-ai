-- The real index from a later file, minus the guess made from an earlier file.
-- A guess is not scored against a month that was already in the same file.
-- The label says this difference is not an ABS number.

with later_actual as (
    select distinct on (guess.file_id, guess.guess_time_period)
        guess.file_id as guess_file_id,
        actual.file_id as actual_file_id,
        guess.guess_time_period,
        guess.guess_month_start,
        guess.guess_value,
        actual.index_value as actual_index_value
    from {{ ref('cpi_next_month_guess') }} as guess
    join {{ source('bronze', 'cpi_file') }} as guess_file
        on guess_file.file_id = guess.file_id
    join {{ ref('cpi_month') }} as actual
        on actual.time_period = guess.guess_time_period
        and actual.region = guess.region
        and actual.index_name = guess.index_name
        and actual.frequency = guess.frequency
    join {{ source('bronze', 'cpi_file') }} as actual_file
        on actual_file.file_id = actual.file_id
    where actual_file.ingested_at > guess_file.ingested_at
        or (
            actual_file.ingested_at = guess_file.ingested_at
            and actual_file.file_id > guess_file.file_id
        )
    order by
        guess.file_id,
        guess.guess_time_period,
        actual_file.ingested_at desc,
        actual_file.file_id desc
)

select
    guess_file_id,
    actual_file_id,
    guess_time_period,
    guess_month_start,
    guess_value,
    actual_index_value,
    (actual_index_value - guess_value)::numeric(12, 4) as error_value,
    'forecast error, not an ABS figure' as label,
    current_timestamp as built_at
from later_actual
