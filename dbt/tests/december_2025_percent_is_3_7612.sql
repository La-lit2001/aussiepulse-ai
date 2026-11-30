-- December 2025 must stay a 3.7612 percent change from December 2024.
-- This query returns a row only when that stored percent is missing or different.
-- dbt fails the test when any row comes back.

with december as (
    select percent_change
    from {{ ref('cpi_annual_change') }}
    where time_period = '2025-12'
)

select percent_change
from december
where percent_change is distinct from 3.7612::numeric(10, 4)

union all

select null::numeric(10, 4) as percent_change
where not exists (select 1 from december)
