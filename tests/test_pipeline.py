"""The daily job writes a diary row when the download works and when it fails."""

import urllib.error
from pathlib import Path

import os

import psycopg
import pytest

from aussiepulse.pipeline.run_daily import run_pipeline

DECEMBER = Path(__file__).parent / "fixtures" / "cpi_two_decembers.csv"


@pytest.fixture
def database_url():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set, so the pipeline diary is not run.")
    try:
        with psycopg.connect(url) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as error:
        pytest.skip(f"PostgreSQL is not reachable: {error}")
    return url


def test_a_failed_download_is_written_in_the_diary(database_url, tmp_path):
    def broken_download(_url: str) -> bytes:
        raise urllib.error.URLError("ABS did not answer")

    result = run_pipeline(database_url, download=broken_download, destination=tmp_path / "cpi.csv")
    assert result["status"] == "failed"
    assert "did not answer" in result["error_message"]

    with psycopg.connect(database_url) as connection:
        stored = connection.execute(
            "SELECT status, error_message FROM pipeline.run WHERE run_id = %s",
            (result["run_id"],),
        ).fetchone()
    assert stored[0] == "failed"
    assert "did not answer" in stored[1]


def test_a_successful_run_records_the_december_comparison(database_url, tmp_path):
    payload = DECEMBER.read_bytes()

    def ready_download(_url: str) -> bytes:
        return payload

    result = run_pipeline(database_url, download=ready_download, destination=tmp_path / "cpi.csv")
    assert result["status"] == "success"
    assert result["months_stored"] == 2
    assert result["comparisons"] == 1
