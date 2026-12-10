"""Copy the raw Wage Price Index file into its own bronze tables."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import psycopg

from aussiepulse.ingest.wpi import SERIES_ID, SOURCE_NAME, WPI_SERIES_URL
from aussiepulse.warehouse.load_bronze import ROOT, read_bronze_rows, read_dotenv

LOGGER = logging.getLogger("aussiepulse.warehouse.load_wpi")

SCHEMA_PATH = ROOT / "sql" / "bronze" / "002_wpi_bronze.sql"
DEFAULT_CSV = ROOT / "data" / "bronze" / "wpi" / "wpi_australia_total_hourly_original.csv"
DEFAULT_MANIFEST = DEFAULT_CSV.with_name("manifest.json")


def load_wpi_csv(database_url: str, csv_path: Path, manifest_path: Path | None = None) -> dict[str, int]:
    """Insert one wage file once. The CPI tables are not touched."""

    payload = csv_path.read_bytes()
    rows = read_bronze_rows(payload.decode("utf-8"))
    digest = hashlib.sha256(payload).hexdigest()
    if manifest_path is not None and manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        manifest = {
            "source_name": SOURCE_NAME,
            "series_id": SERIES_ID,
            "source_url": WPI_SERIES_URL,
            "downloaded_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        }
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(schema_sql)
            cursor.execute(
                """
                INSERT INTO bronze.wpi_file (
                    source_name, series_id, source_url, sha256, downloaded_at, byte_count
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (sha256) DO NOTHING
                RETURNING file_id
                """,
                (
                    manifest.get("source_name", SOURCE_NAME),
                    manifest.get("series_id", SERIES_ID),
                    manifest.get("source_url", WPI_SERIES_URL),
                    digest,
                    manifest["downloaded_at"],
                    len(payload),
                ),
            )
            inserted_file = cursor.fetchone()
            file_id = cursor.execute(
                "SELECT file_id FROM bronze.wpi_file WHERE sha256 = %s",
                (digest,),
            ).fetchone()[0]
            cursor.executemany(
                """
                INSERT INTO bronze.wpi_row (
                    file_id, source_row_number, raw_line,
                    time_period, obs_value, region, index_name, frequency
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (file_id, source_row_number) DO NOTHING
                """,
                [
                    (
                        file_id,
                        row.source_row_number,
                        row.raw_line,
                        row.time_period,
                        row.obs_value,
                        row.region,
                        row.index_name,
                        row.frequency,
                    )
                    for row in rows
                ],
            )
            stored_rows = cursor.execute(
                "SELECT count(*) FROM bronze.wpi_row WHERE file_id = %s",
                (file_id,),
            ).fetchone()[0]
        connection.commit()
    LOGGER.info("Stored wage file %s with %s rows.", digest[:12], stored_rows)
    return {
        "file_inserted": 1 if inserted_file else 0,
        "rows_stored": stored_rows,
        "sha256": digest,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    read_dotenv(ROOT / ".env")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Set DATABASE_URL. Copy .env.example to .env and start the database.")
    if not DEFAULT_CSV.exists():
        raise SystemExit("Missing wage CSV. Run python -m aussiepulse.ingest.wpi first.")
    result = load_wpi_csv(database_url, DEFAULT_CSV, DEFAULT_MANIFEST)
    print(f"file_inserted={result['file_inserted']}")
    print(f"rows_stored={result['rows_stored']}")


if __name__ == "__main__":
    main()
