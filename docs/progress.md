# Progress

Updated 3 December 2026.

## Done

- Chose one real source: ABS monthly All groups CPI for Australia.
- Confirmed the Data API returns that series.
- Repository holds a downloader that saves the file unchanged and writes a manifest.
- Unit tests read a two-row fixture. They do not call the ABS website.
- PostgreSQL can store each raw line in `bronze.cpi_row`. Loading the same file twice does not duplicate it.
- Silver keeps one checked number per month in `silver.cpi_month`. Rows that fail a check are listed in `silver.cpi_rejection`.
- Gold stores each month in `gold.cpi_annual_change`, with the change from the same month one year earlier when that month exists.
- `python -m aussiepulse.pipeline.run_daily` runs those steps once. `pipeline.run` records success or the download error. Windows Task Scheduler can call `scripts/run_daily.ps1` every morning.
- `python -m aussiepulse.app.server` opens a page on http://127.0.0.1:8741 with the latest year-ago change and the last diary row.
- The page accepts a question. The answer comes from one stored month and names that month. A missing month is refused.
- dbt rebuilds `silver.cpi_month`, `silver.cpi_rejection`, and `gold.cpi_annual_change` from bronze. A dbt test requires the December 2025 percent change to stay 3.7612.
- Airflow DAG `aussiepulse_daily` starts that same script at 07:00 Australia/Sydney. It retries once. It does not calculate a price.
- PySpark reads the bronze CSV and checks that December 2025 is still 100.97. It does not write to PostgreSQL.

## Next, after this slice is understood

Store one labelled guess for the next month beside the gold table. The guess is the latest index plus the last year-ago change, and it is not described as an ABS figure. That guess is not built yet.
