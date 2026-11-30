"""Turn bronze text rows into one checked price per month.

Bronze keeps the original words. Silver keeps only rows that pass the
checks, and it stores the price as a number.

The checks below are the plain-Python version of the rules. The tables
themselves are rebuilt by the dbt models in dbt/models/silver.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import psycopg

from aussiepulse.warehouse.dbt_build import require_file_id, run_dbt
from aussiepulse.warehouse.load_bronze import read_dotenv

LOGGER = logging.getLogger("aussiepulse.warehouse.build_silver")

ROOT = Path(__file__).resolve().parents[3]
MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


@dataclass(frozen=True)
class BronzeFields:
    """The text fields we read from one bronze row."""

    bronze_row_id: int
    time_period: str | None
    obs_value: str | None
    region: str | None
    index_name: str | None
    frequency: str | None


@dataclass(frozen=True)
class AcceptedMonth:
    bronze_row_id: int
    time_period: str
    month_start: date
    index_value: Decimal
    region: str
    index_name: str
    frequency: str


@dataclass(frozen=True)
class RejectedMonth:
    bronze_row_id: int
    reason: str


def check_one(row: BronzeFields) -> AcceptedMonth | RejectedMonth:
    """Decide whether one bronze row is safe to treat as a price."""

    period = (row.time_period or "").strip()
    if not period:
        return RejectedMonth(row.bronze_row_id, "missing_month")
    if MONTH_PATTERN.fullmatch(period) is None:
        return RejectedMonth(row.bronze_row_id, "bad_month")

    raw_price = (row.obs_value or "").strip()
    if not raw_price:
        return RejectedMonth(row.bronze_row_id, "missing_price")
    try:
        price = Decimal(raw_price)
    except InvalidOperation:
        return RejectedMonth(row.bronze_row_id, "bad_price")

    region = (row.region or "").strip()
    index_name = (row.index_name or "").strip()
    frequency = (row.frequency or "").strip()
    if not region or not index_name or not frequency:
        return RejectedMonth(row.bronze_row_id, "missing_label")

    year, month = period.split("-")
    return AcceptedMonth(
        bronze_row_id=row.bronze_row_id,
        time_period=period,
        month_start=date(int(year), int(month), 1),
        index_value=price,
        region=region,
        index_name=index_name,
        frequency=frequency,
    )


def classify_rows(rows: list[BronzeFields]) -> tuple[list[AcceptedMonth], list[RejectedMonth]]:
    """Check every row. A repeated month is kept once and the extra copy is rejected."""

    accepted: list[AcceptedMonth] = []
    rejected: list[RejectedMonth] = []
    seen: set[tuple[str, str, str, str]] = set()
    for row in rows:
        result = check_one(row)
        if isinstance(result, RejectedMonth):
            rejected.append(result)
            continue
        key = (result.time_period, result.region, result.index_name, result.frequency)
        if key in seen:
            rejected.append(RejectedMonth(row.bronze_row_id, "duplicate_month"))
            continue
        seen.add(key)
        accepted.append(result)
    return accepted, rejected


def build_silver(database_url: str, sha256: str | None = None) -> dict[str, int]:
    """Rebuild the silver tables from bronze. dbt writes the rows."""

    file_id = require_file_id(database_url, sha256)
    run_dbt(database_url, ["run", "--select", "cpi_month", "cpi_rejection"])
    with psycopg.connect(database_url) as connection:
        kept = connection.execute(
            "SELECT count(*) FROM silver.cpi_month WHERE file_id = %s",
            (file_id,),
        ).fetchone()[0]
        rejected = connection.execute(
            "SELECT count(*) FROM silver.cpi_rejection WHERE file_id = %s",
            (file_id,),
        ).fetchone()[0]
    LOGGER.info("Silver kept %s months and rejected %s rows.", kept, rejected)
    return {"months_kept": kept, "rows_rejected": rejected}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    read_dotenv(ROOT / ".env")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Set DATABASE_URL. Copy .env.example to .env and start the database.")
    result = build_silver(database_url)
    print(f"months_kept={result['months_kept']}")
    print(f"rows_rejected={result['rows_rejected']}")


if __name__ == "__main__":
    main()
