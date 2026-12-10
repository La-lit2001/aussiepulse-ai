# AussiePulse AI

A practice data platform for one question: **what did the Australian Consumer Price Index do, and can we show the ABS file the number came from?**

A second series, the Wage Price Index, is stored in its own tables. It is not used for the CPI guess or the CPI forecast error.

## Run the whole project

Install Python 3.12 and Docker Desktop. Open PowerShell in the project folder. If `python` is an older Python, use `py -3.12` in every command below instead of `python`, and use `py -3.12 -m pip` instead of `pip`.

```powershell
Copy-Item .env.example .env
docker compose up -d
py -3.12 -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
py -3.12 -m aussiepulse.pipeline.run_daily
py -3.12 -m aussiepulse.app.server
```

Leave that window open. In a browser, open http://127.0.0.1:18741/

The page shows the latest CPI change, the labelled guess, and the forecast error when a later file contains the guessed month. Ask “What changed in December 2025?”

The wage series is a separate command. Run it after the database is up:

```powershell
python -m aussiepulse.ingest.wpi
python -m aussiepulse.warehouse.load_wpi
python -m aussiepulse.warehouse.build_wpi
```

A good wage run prints `latest=2025-Q4` and `percent_change=3.4393` when the ABS file still has December quarter 2024 as 154.1 and December quarter 2025 as 159.4. Those rows are not written into the CPI tables.

## What works now

The script downloads monthly All groups CPI for Australia from the [ABS Data API](https://www.abs.gov.au/statistics/application-programming-interfaces-apis/data-api-user-guide). It writes:

- `data/bronze/cpi/cpi_australia_all_groups_monthly.csv` — the file as the ABS sent it
- `data/bronze/cpi/manifest.json` — the URL, the download time, and a checksum

Those two files are left out of git on purpose. Anyone can recreate them with the command below. The tests use a tiny fixture instead of calling the website.

## Run it

From the repository root, on Windows PowerShell or any other terminal:

```powershell
$env:PYTHONPATH = "src"
python src/aussiepulse/ingest/cpi.py
```

A good run prints `rows=30` or another count the ABS returns that day, then `earliest=` and `latest=`. On 12 November 2026 this series came back as 30 months, from 2024-04 to 2026-09. The file is not in date order. The script sorts only the summary it prints. The saved CSV stays in the ABS order.

## Put the file in the database

PostgreSQL is the program that holds tables. Docker starts it on your computer with one command. Install Docker Desktop first, and leave it running.

```powershell
Copy-Item .env.example .env
docker compose up -d
pip install -r requirements.txt
$env:PYTHONPATH = "src"
python -m aussiepulse.warehouse.load_bronze
```

The first run prints `file_inserted=1` and `rows_stored=` followed by the number of data lines. Run the same command again. It prints `file_inserted=0` and the same `rows_stored`. The second run found the file was already there, so it did not add the months a second time.

The price stays text in this table, such as `97.31`. The original CSV is not edited.

## Check the rows

Silver means the checked copy. A good row has a real month, such as `2024-12`, and a price that can be read as a number. That number is stored on the first day of the month. A blank price is not thrown away from the original table. It is listed in `silver.cpi_rejection` with the reason `missing_price`. If the same month appears twice, one copy is kept.

Run this after the bronze load:

```powershell
python -m aussiepulse.warehouse.build_silver
```

A good run on the full ABS file prints `months_kept=` and `rows_rejected=0`. Run it again and the counts stay the same. The command rebuilds the checked table instead of adding a second copy.

## Compare with last year

Gold is the answer a person would ask. For each checked month, the program looks for the same month one year earlier. December 2025 is compared with December 2024. The difference is stored as points and as a percent. A month that has no earlier year is still stored, with an empty change.

```powershell
python -m aussiepulse.warehouse.build_gold
```

The printout includes `months_stored=`, `comparisons=`, and a `latest=` line for the newest month that has a comparison. Run it again and the counts stay the same. Rebuild silver before rebuilding gold if you have loaded a new file.

## The same sums, written in dbt

dbt is a tool that runs SQL in a set order and then checks the result. The silver check and the gold comparison now live in `dbt/models`. `build_silver` and `build_gold` call that SQL. You still use the same two Python commands.

One dbt test refuses to pass if December 2025 is not a **3.7612** percent change from December 2024. After the two commands above, run:

```powershell
python -m aussiepulse.warehouse.dbt_build test
```

A good run prints `PASS=1`. Load a CPI file first. On an empty database the test fails, because December 2025 is not there yet, and the test will not invent it.

## Run the whole path once

One command does the download, the bronze copy, the silver check, and the gold comparison. It writes a diary row in `pipeline.run`. If the ABS website does not answer, that row says `failed` and keeps the error words. The tables from the last successful run stay as they were.

```powershell
python -m aussiepulse.pipeline.run_daily
```

A good run prints `status=success`, then `months_stored=` and `comparisons=`. A bad download prints `status=failed` and `error=`, and the command ends with a failure code.

To run it every morning, keep Docker Desktop running and point Windows Task Scheduler at `scripts/run_daily.ps1`. Change the folder in this example to the folder where you cloned the project:

```powershell
schtasks /Create /TN "AussiePulse" /SC DAILY /ST 07:00 /TR "powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\You\aussiepulse-ai\scripts\run_daily.ps1"
```

## The morning alarm, written in Airflow

Airflow is the clock. At 7:00 Sydney time it presses the same daily script. It does not calculate a price. dbt still does that sum. If the script fails, Airflow tries once more after five minutes. The diary in `pipeline.run` still records the error.

The job is `dags/aussiepulse_daily.py`. Install Airflow in a second step, because it is a large program:

```powershell
pip install -r requirements-airflow.txt
$env:AIRFLOW_HOME = "$pwd\.airflow"
$env:AIRFLOW__CORE__LOAD_EXAMPLES = "false"
$env:AIRFLOW__CORE__DAGS_FOLDER = "$pwd\dags"
$env:PYTHONPATH = "src"
airflow db migrate
airflow dags list
```

`airflow dags list` should show `aussiepulse_daily`. To press the button once, with Docker already running and `DATABASE_URL` set:

```powershell
airflow dags test aussiepulse_daily 2026-12-02
```

Windows Task Scheduler can still call `scripts/run_daily.ps1`. Airflow is the same idea, with a retry and a screen that shows whether the job ran.

## Read the same file with Spark

Spark can read a big file in pieces. This file is small, so the check is still simple: open the saved CSV and read the December 2025 number. Spark does not write to PostgreSQL. If that month is missing, it stops and does not guess.

Install Java 21, then:

```powershell
pip install -r requirements-spark.txt
$env:PYTHONPATH = "src"
python -m aussiepulse.spark.read_bronze data\bronze\cpi\cpi_australia_all_groups_monthly.csv
```

A good run prints `2025-12=100.97`. You can point the same command at `tests\fixtures\cpi_two_decembers.csv` before you have downloaded the full ABS file.

## Open the page

The page shows the latest year-ago change from the last successful run, and the newest diary row.

```powershell
python -m aussiepulse.app.server
```

Open http://127.0.0.1:18741 in a browser. Leave that window running. Stop it with Ctrl+C.

The page has a question box. Ask “What changed in December 2025?” or “What is the latest change?” The answer is a sentence from one stored row, and it names that month. If you ask for a month that is not stored, such as June 2030, the answer says it is not in the table. That box does not use the guess.

The page also shows one guess for the following month. For the two-month sample, December 2025 is 100.97 and the year-ago change is 3.66 points, so the guess for January 2026 is **104.6300**. The sentence says this is a guess, not an ABS figure.

When a later file contains that guessed month, the page stores the forecast error: the real index minus the guess. In the sample, a later file says January 2026 is **105.10**, so the error is **0.4700**. That difference is not an ABS figure. The question box still quotes the real 105.10 and does not quote the error. Rebuild gold after the new file:

```powershell
python -m aussiepulse.warehouse.build_gold
```

## Test it

```powershell
pip install -r requirements.txt
$env:PYTHONPATH = "src"
python -m pytest
```

GitHub Actions runs the same tests on every push.

## Data licence

Based on Australian Bureau of Statistics data. ABS website material is used under [Creative Commons Attribution 4.0](https://www.abs.gov.au/website-privacy-copyright-and-disclaimer).

## What this is not

The database runs on a laptop. The password in `.env.example` is only for that local database. This is a practice project. It has no dashboard and no cloud deployment. The daily run is a script plus Windows Task Scheduler, not a staffed operations desk.

## What is included

The repository holds the CPI path from the raw file through the forecast error, plus the separate wage index. Airflow and Spark are optional extra programs in `requirements-airflow.txt` and `requirements-spark.txt`. The commands above are enough to see the page.
