"""Start the daily CPI script at 7:00 in Sydney.

This file is the alarm clock. It does not download the file and it does
not calculate a price. The script it starts already does those steps.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from airflow.sdk import dag, task
from airflow.timetables.trigger import CronTriggerTimetable

from aussiepulse.pipeline.run_daily import run_pipeline

SYDNEY = ZoneInfo("Australia/Sydney")


def run_daily_cpi() -> str:
    """Press the existing daily script once."""

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Set DATABASE_URL before Airflow runs this task.")
    result = run_pipeline(database_url)
    if result["status"] != "success":
        raise RuntimeError(str(result.get("error_message") or "daily run failed"))
    return str(result["status"])


@dag(
    dag_id="aussiepulse_daily",
    description="Start the daily CPI script. The price sum stays in dbt.",
    schedule=CronTriggerTimetable("0 7 * * *", timezone=SYDNEY),
    start_date=datetime(2026, 11, 1, tzinfo=SYDNEY),
    catchup=False,
    tags=["aussiepulse"],
    default_args={"retries": 1, "retry_delay": timedelta(minutes=5)},
)
def aussiepulse_daily():
    task(run_daily_cpi, task_id="run_daily_cpi")()


aussiepulse_daily()
