"""Run the whole CPI path once, and write down whether it worked.

The path is: download the file, copy it to bronze, check silver, then
build the gold comparison. If the download fails, the error is saved
in pipeline.run and the older tables are left as they were.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import psycopg

from aussiepulse.ingest.cpi import CPI_SERIES_URL, download_bytes, parse_cpi_csv, save_bronze
from aussiepulse.warehouse.build_gold import build_gold
from aussiepulse.warehouse.build_silver import build_silver
from aussiepulse.warehouse.load_bronze import ROOT, load_csv, read_dotenv

LOGGER = logging.getLogger("aussiepulse.pipeline.run_daily")

SCHEMA_PATH = ROOT / "sql" / "pipeline" / "001_pipeline_run.sql"
DEFAULT_CSV = ROOT / "data" / "bronze" / "cpi" / "cpi_australia_all_groups_monthly.csv"


def run_pipeline(database_url: str, download=download_bytes, destination: Path = DEFAULT_CSV) -> dict[str, str | int | None]:
    """Do one full run and return the diary row that was written."""

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with psycopg.connect(database_url) as connection:
        connection.execute(schema_sql)
        run_id = connection.execute(
            "INSERT INTO pipeline.run (status) VALUES ('running') RETURNING run_id"
        ).fetchone()[0]
        connection.commit()

    try:
        payload = download(CPI_SERIES_URL)
        parse_cpi_csv(payload.decode("utf-8"))
        manifest = save_bronze(destination, payload, CPI_SERIES_URL)
        load_csv(database_url, destination, destination.with_name("manifest.json"))
        build_silver(database_url, manifest["sha256"])
        gold = build_gold(database_url, manifest["sha256"])
    except Exception as error:
        message = str(error)
        LOGGER.error("Pipeline run %s failed: %s", run_id, message)
        _finish(database_url, run_id, "failed", message, None, None, None)
        return {"run_id": run_id, "status": "failed", "error_message": message}

    _finish(
        database_url,
        run_id,
        "success",
        None,
        manifest["sha256"],
        gold["months_stored"],
        gold["comparisons"],
    )
    return {
        "run_id": run_id,
        "status": "success",
        "sha256": manifest["sha256"],
        "months_stored": gold["months_stored"],
        "comparisons": gold["comparisons"],
    }


def _finish(database_url, run_id, status, error_message, sha256, months_stored, comparisons) -> None:
    with psycopg.connect(database_url) as connection:
        connection.execute(
            """
            UPDATE pipeline.run
            SET finished_at = now(),
                status = %s,
                error_message = %s,
                sha256 = %s,
                months_stored = %s,
                comparisons = %s
            WHERE run_id = %s
            """,
            (status, error_message, sha256, months_stored, comparisons, run_id),
        )
        connection.commit()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    read_dotenv(ROOT / ".env")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Set DATABASE_URL. Copy .env.example to .env and start the database.")
    result = run_pipeline(database_url)
    print(f"run_id={result['run_id']}")
    print(f"status={result['status']}")
    if result["status"] == "failed":
        print(f"error={result['error_message']}")
        raise SystemExit(1)
    print(f"months_stored={result['months_stored']}")
    print(f"comparisons={result['comparisons']}")


if __name__ == "__main__":
    main()
