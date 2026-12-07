"""The next-month guess adds the last year-ago change and says it is not official."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import os

import psycopg
import pytest

from aussiepulse.app.answer import answer_question
from aussiepulse.app.server import render_page
from aussiepulse.pipeline.run_daily import run_pipeline
from aussiepulse.warehouse.guess import latest_guess, next_month_guess

DECEMBER = Path(__file__).parent / "fixtures" / "cpi_two_decembers.csv"


def test_december_2025_plus_the_year_ago_change_is_january_2026():
    guess = next_month_guess(date(2025, 12, 1), Decimal("100.97"), Decimal("3.6600"))
    assert guess.guess_time_period == "2026-01"
    assert guess.guess_value == Decimal("104.6300")
    assert guess.label == "guess, not an ABS figure"


@pytest.fixture
def database_url():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set, so the guess is not stored.")
    try:
        with psycopg.connect(url) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as error:
        pytest.skip(f"PostgreSQL is not reachable: {error}")
    return url


def test_the_stored_guess_is_labelled_and_the_question_box_does_not_use_it(database_url, tmp_path):
    payload = DECEMBER.read_bytes()

    def ready_download(_url: str) -> bytes:
        return payload

    result = run_pipeline(database_url, download=ready_download, destination=tmp_path / "cpi.csv")
    stored = latest_guess(database_url, result["sha256"])
    assert stored is not None
    assert stored.based_on_time_period == "2025-12"
    assert stored.guess_time_period == "2026-01"
    assert stored.guess_value == Decimal("104.6300")
    assert stored.label == "guess, not an ABS figure"

    page = render_page(database_url, "")
    assert "not an ABS figure" in page
    assert "104.6300" in page
    assert "2026-01" in page

    reply = answer_question(database_url, "What changed in January 2026?", result["sha256"])
    assert "2026-01 is not in the stored table" in reply
    assert "104.6300" not in reply
