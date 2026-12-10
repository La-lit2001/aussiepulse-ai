# Architecture, slice 1

AussiePulse keeps official Australian numbers in layers.

```text
ABS Data API
    |
    v
Bronze: the CSV, unchanged, plus a manifest
    |
    v
Silver: one checked row per month          (not built yet)
    |
    v
Gold: change versus the same month last year (not built yet)
    |
    +--> dashboard                           (not built yet)
    +--> assistant that cites a gold row     (not built yet)
```

The download script saves the ABS response as bytes. It does not round numbers or drop months.

`bronze.cpi_file` records the checksum. `bronze.cpi_row` records each original line. Prices stay text there.

Silver reads those lines. A valid line becomes one row in `silver.cpi_month`, with the price stored as a number on the first day of that month. A line that fails a check is written to `silver.cpi_rejection` and left unchanged in bronze.

Gold reads the silver months. `gold.cpi_annual_change` stores the index, the index from 12 months earlier, the point change, and the percent change. The match is the same region, index, and frequency. An early month with no prior year keeps empty change columns.

Those two builds are dbt models. `dbt/models/intermediate/int_cpi_checked.sql` accepts or rejects each bronze row. `dbt/models/silver` writes the kept months and the rejection list. `dbt/models/gold/cpi_annual_change.sql` does the year-ago subtraction. `dbt/tests/december_2025_percent_is_3_7612.sql` fails when that stored percent is missing or is not 3.7612. The Python files `build_silver.py` and `build_gold.py` still hold the same rules in small functions, so the rules can be read without SQL. The commands call dbt to fill the tables.

The daily command runs download, bronze, silver, and gold in that order. `pipeline.run` stores one diary row per attempt. A failed download does not delete the previous bronze, silver, or gold rows. Windows Task Scheduler can call `scripts/run_daily.ps1`. The Airflow DAG `aussiepulse_daily` calls the same Python command at 07:00 Australia/Sydney and retries it once. The DAG does not contain the price formula.

The page at `python -m aussiepulse.app.server` reads the latest successful run and prints its newest year-ago change, plus the newest diary row. It does not calculate a new number. It only shows what is already in PostgreSQL.

`gold.cpi_next_month_guess` stores one row per file. It takes the newest month that has a year-ago point change, moves one month forward, and adds that point change to the index. The label is `guess, not an ABS figure`. The page prints that sentence. The question box still reads only `gold.cpi_annual_change`, so asking for the guessed month does not return the guess as if the ABS had published it.

`gold.cpi_forecast_error` compares that guess with the same month in a file stored later. The error is the real index minus the guess. A month already present in the file that made the guess is not used as the real answer. The label is `forecast error, not an ABS figure`.

A question on that page is matched to one stored month, such as `2025-12`. The sentence quotes that row. If the month is missing, the answer says so and does not invent an index value.

The laptop folder `data/bronze/` stands in for a cloud file store such as Azure Data Lake. We are not spending cloud money in this slice.

PySpark reads that same CSV as a second check. `python -m aussiepulse.spark.read_bronze` prints the December 2025 index from the file. The number has to be 100.97. Spark does not load PostgreSQL and does not replace dbt.

The Wage Price Index uses `bronze.wpi_row`, `silver.wpi_quarter`, and `gold.wpi_annual_change`. It compares a quarter with the same quarter one year earlier. It does not write into the CPI tables, and `gold.cpi_next_month_guess` does not read it.

The series is All groups CPI, Australia, original, monthly.

`https://data.api.abs.gov.au/rest/data/ABS,CPI,2.0.0/1.10001.10.50.M?startPeriod=2020-01&format=csvfilewithlabels`

ABS website material is under Creative Commons Attribution 4.0. Anything we calculate later is labelled "Based on Australian Bureau of Statistics data."
