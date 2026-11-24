"""The page shows the latest CPI change and the last diary row."""

from pathlib import Path

import os

import psycopg
import pytest

from aussiepulse.app.server import render_page
from aussiepulse.pipeline.run_daily import run_pipeline

DECEMBER = Path(__file__).parent / "fixtures" / "cpi_two_decembers.csv"


@pytest.fixture
def database_url():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set, so the page is not built.")
    try:
        with psycopg.connect(url) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as error:
        pytest.skip(f"PostgreSQL is not reachable: {error}")
    return url


def test_page_shows_the_december_change_and_a_successful_run(database_url, tmp_path):
    payload = DECEMBER.read_bytes()

    def ready_download(_url: str) -> bytes:
        return payload

    run_pipeline(database_url, download=ready_download, destination=tmp_path / "cpi.csv")
    page = render_page(database_url)
    assert "2025-12" in page
    assert "3.7612%" in page
    assert "success" in page
