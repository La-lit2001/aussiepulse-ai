"""The wage index stays out of the CPI tables."""

from decimal import Decimal
from pathlib import Path

import os

import psycopg
import pytest

from aussiepulse.warehouse.build_gold import change_from_previous
from aussiepulse.warehouse.build_wpi import build_wpi
from aussiepulse.warehouse.load_wpi import load_wpi_csv

FIXTURE = Path(__file__).parent / "fixtures" / "wpi_two_quarters.csv"


def test_the_2025_december_quarter_is_3_4393_percent_above_2024():
    difference, percent = change_from_previous(Decimal("159.4"), Decimal("154.1"))
    assert difference == Decimal("5.3000")
    assert percent == Decimal("3.4393")


@pytest.fixture
def database_url():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set, so the wage tables are not built.")
    try:
        with psycopg.connect(url) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as error:
        pytest.skip(f"PostgreSQL is not reachable: {error}")
    return url


def test_wage_rows_are_stored_apart_from_cpi(database_url, tmp_path):
    copy = tmp_path / "wpi.csv"
    copy.write_bytes(FIXTURE.read_bytes())
    loaded = load_wpi_csv(database_url, copy)
    result = build_wpi(database_url, loaded["sha256"])
    assert result["quarters"] == 2
    assert result["time_period"] == "2025-Q4"
    assert result["previous_time_period"] == "2024-Q4"
    assert result["index_change"] == Decimal("5.3000")
    assert result["percent_change"] == Decimal("3.4393")

    with psycopg.connect(database_url) as connection:
        try:
            cpi_rows = connection.execute(
                """
                SELECT count(*)
                FROM bronze.cpi_row AS row
                JOIN bronze.cpi_file AS file ON file.file_id = row.file_id
                WHERE file.sha256 = %s
                """,
                (loaded["sha256"],),
            ).fetchone()[0]
        except psycopg.errors.UndefinedTable:
            cpi_rows = 0
    assert cpi_rows == 0
