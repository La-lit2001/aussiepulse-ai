-- One wage row, plus a reason when it cannot be kept.
-- Quarters look like 2025-Q4. A repeated quarter is kept once.

with source as (
    select
        row.file_id,
        row.row_id as bronze_row_id,
        row.source_row_number,
        btrim(coalesce(row.time_period, '')) as time_period,
        btrim(coalesce(row.obs_value, '')) as obs_value,
        btrim(coalesce(row.region, '')) as region,
        btrim(coalesce(row.index_name, '')) as index_name,
        btrim(coalesce(row.frequency, '')) as frequency
    from {{ source('bronze', 'wpi_row') }} as row
),

classified as (
    select
        source.*,
        case
            when source.time_period = '' then 'missing_quarter'
            when source.time_period !~ '^\d{4}-Q[1-4]$' then 'bad_quarter'
            when source.obs_value = '' then 'missing_price'
            when source.obs_value !~ '^[+-]?[0-9]+(\.[0-9]+)?$' then 'bad_price'
            when source.region = '' or source.index_name = '' or source.frequency = '' then 'missing_label'
            else null
        end as check_reason
    from source
),

ranked as (
    select
        classified.*,
        case
            when classified.check_reason is null then row_number() over (
                partition by
                    classified.file_id,
                    classified.time_period,
                    classified.region,
                    classified.index_name,
                    classified.frequency
                order by classified.source_row_number
            )
            else null
        end as keep_rank
    from classified
)

select
    file_id,
    bronze_row_id,
    time_period,
    obs_value,
    region,
    index_name,
    frequency,
    case
        when check_reason is not null then check_reason
        when keep_rank > 1 then 'duplicate_quarter'
        else null
    end as reason
from ranked
