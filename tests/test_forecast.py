"""A later file can be scored against an earlier guess. The difference is not official."""

from decimal import Decimal
from pathlib import Path

import os

import psycopg
import pytest

from aussiepulse.app.answer import answer_question
from aussiepulse.app.server import render_page
from aussiepulse.pipeline.run_daily import run_pipeline
from aussiepulse.warehouse.forecast import forecast_error, latest_forecast_error

EARLIER = Path(__file__).parent / "fixtures" / "cpi_two_decembers.csv"
LATER = Path(__file__).parent / "fixtures" / "cpi_with_january_2026.csv"


def test_real_minus_guess_for_january_2026_is_0_47():
    assert forecast_error(Decimal("104.6300"), Decimal("105.10")) == Decimal("0.4700")


@pytest.fixture
def database_url():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set, so the forecast error is not stored.")
    try:
        with psycopg.connect(url) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as error:
        pytest.skip(f"PostgreSQL is not reachable: {error}")
    return url


def test_a_later_file_stores_the_error_and_the_question_box_quotes_the_real_index(database_url, tmp_path):
    earlier = EARLIER.read_bytes()
    later = LATER.read_bytes()

    def first_download(_url: str) -> bytes:
        return earlier

    def second_download(_url: str) -> bytes:
        return later

    run_pipeline(database_url, download=first_download, destination=tmp_path / "earlier.csv")
    run_pipeline(database_url, download=second_download, destination=tmp_path / "later.csv")

    stored = latest_forecast_error(database_url)
    assert stored is not None
    assert stored.guess_time_period == "2026-01"
    assert stored.guess_value == Decimal("104.6300")
    assert stored.actual_index_value == Decimal("105.1000")
    assert stored.error_value == Decimal("0.4700")
    assert stored.label == "forecast error, not an ABS figure"

    page = render_page(database_url)
    assert "forecast error, not an ABS figure" in page
    assert "0.4700" in page
    assert "105.1000" in page

    reply = answer_question(database_url, "What changed in January 2026?", None)
    assert "2026-01" in reply
    assert "105.1000" in reply
    assert "will not invent" in reply
    assert "forecast error" not in reply
    assert "104.6300" not in reply
