"""dbt must keep December 2025 as a 3.7612 percent change."""

import os
from pathlib import Path

import psycopg
import pytest

from aussiepulse.warehouse.build_gold import build_gold
from aussiepulse.warehouse.build_silver import build_silver
from aussiepulse.warehouse.dbt_build import run_dbt
from aussiepulse.warehouse.load_bronze import load_csv

DECEMBER = Path(__file__).parent / "fixtures" / "cpi_two_decembers.csv"


@pytest.fixture
def database_url():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set, so dbt is not run.")
    try:
        with psycopg.connect(url) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as error:
        pytest.skip(f"PostgreSQL is not reachable: {error}")
    return url


def test_dbt_accepts_the_december_percent(database_url, tmp_path):
    copy = tmp_path / "cpi.csv"
    copy.write_bytes(DECEMBER.read_bytes())
    load_csv(database_url, copy)
    build_silver(database_url)
    build_gold(database_url)
    output = run_dbt(database_url, ["test", "--select", "december_2025_percent_is_3_7612"])
    assert "PASS" in output
    assert "december_2025_percent_is_3_7612" in output
