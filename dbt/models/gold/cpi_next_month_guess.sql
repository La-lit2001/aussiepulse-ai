-- One guess for the month after the latest year-ago comparison in each file.
-- The guess is the latest index plus that point change.
-- The label says this is not an ABS number.

with latest as (
    select distinct on (change.file_id)
        change.file_id,
        change.time_period,
        change.month_start,
        change.index_value,
        change.index_change,
        change.region,
        change.index_name,
        change.frequency
    from {{ ref('cpi_annual_change') }} as change
    where change.index_change is not null
    order by change.file_id, change.month_start desc
)

select
    file_id,
    time_period as based_on_time_period,
    to_char((month_start + interval '1 month')::date, 'YYYY-MM') as guess_time_period,
    (month_start + interval '1 month')::date as guess_month_start,
    index_value as based_on_index_value,
    index_change,
    (index_value + index_change)::numeric(12, 4) as guess_value,
    region,
    index_name,
    frequency,
    'guess, not an ABS figure' as label,
    current_timestamp as built_at
from latest
