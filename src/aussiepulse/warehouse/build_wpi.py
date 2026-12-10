"""Build the wage silver and gold tables.

These tables are not the CPI tables. The CPI guess does not read them.
"""

from __future__ import annotations

import logging
import os
from decimal import Decimal

import psycopg

from aussiepulse.warehouse.dbt_build import run_dbt
from aussiepulse.warehouse.load_bronze import ROOT, read_dotenv

LOGGER = logging.getLogger("aussiepulse.warehouse.build_wpi")


def build_wpi(database_url: str, sha256: str | None = None) -> dict[str, str | int | Decimal | None]:
    """Rebuild wage quarters and the year-ago comparison from bronze."""

    with psycopg.connect(database_url) as connection:
        if sha256 is None:
            found = connection.execute(
                """
                SELECT file_id
                FROM bronze.wpi_file
                ORDER BY ingested_at DESC, file_id DESC
                LIMIT 1
                """
            ).fetchone()
        else:
            found = connection.execute(
                "SELECT file_id FROM bronze.wpi_file WHERE sha256 = %s",
                (sha256,),
            ).fetchone()
    if found is None:
        raise ValueError("No bronze wage file is loaded. Load the CSV before building it.")
    file_id = found[0]
    run_dbt(
        database_url,
        ["run", "--select", "wpi_quarter", "wpi_rejection", "wpi_annual_change"],
    )
    with psycopg.connect(database_url) as connection:
        quarters = connection.execute(
            "SELECT count(*) FROM silver.wpi_quarter WHERE file_id = %s",
            (file_id,),
        ).fetchone()[0]
        latest = connection.execute(
            """
            SELECT time_period, index_value, previous_time_period, index_change, percent_change
            FROM gold.wpi_annual_change
            WHERE file_id = %s AND percent_change IS NOT NULL
            ORDER BY quarter_start DESC
            LIMIT 1
            """,
            (file_id,),
        ).fetchone()
    LOGGER.info("Wage quarters stored: %s.", quarters)
    if latest is None:
        return {"quarters": quarters, "time_period": None, "percent_change": None}
    return {
        "quarters": quarters,
        "time_period": latest[0],
        "index_value": latest[1],
        "previous_time_period": latest[2],
        "index_change": latest[3],
        "percent_change": latest[4],
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    read_dotenv(ROOT / ".env")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Set DATABASE_URL. Copy .env.example to .env and start the database.")
    result = build_wpi(database_url)
    print(f"quarters={result['quarters']}")
    if result["time_period"] is None:
        print("latest=none")
        return
    print(
        f"latest={result['time_period']} index={result['index_value']} "
        f"previous={result['previous_time_period']} change={result['index_change']} "
        f"percent_change={result['percent_change']}"
    )


if __name__ == "__main__":
    main()
