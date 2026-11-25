"""Questions may use a stored month and must refuse any other number."""

from pathlib import Path

import os

import psycopg
import pytest

from aussiepulse.app.answer import answer_question, asked_period
from aussiepulse.app.server import render_page
from aussiepulse.pipeline.run_daily import run_pipeline

DECEMBER = Path(__file__).parent / "fixtures" / "cpi_two_decembers.csv"


def test_december_2025_is_read_as_2025_12():
    assert asked_period("What changed in December 2025?") == "2025-12"


def test_a_question_with_no_month_does_not_pick_one():
    assert asked_period("What is the weather?") is None


@pytest.fixture
def database_url():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set, so the question is not answered.")
    try:
        with psycopg.connect(url) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as error:
        pytest.skip(f"PostgreSQL is not reachable: {error}")
    return url


def test_december_answer_uses_the_stored_row_and_a_missing_month_is_refused(database_url, tmp_path):
    payload = DECEMBER.read_bytes()

    def ready_download(_url: str) -> bytes:
        return payload

    run_pipeline(database_url, download=ready_download, destination=tmp_path / "cpi.csv")
    answer = answer_question(database_url, "What changed in December 2025?", None)
    assert "2025-12" in answer
    assert "100.97" in answer
    assert "3.7612%" in answer

    missing = answer_question(database_url, "What changed in June 2030?", None)
    assert "2030-06 is not in the stored table" in missing
    assert "100.97" not in missing

    page = render_page(database_url, "What changed in December 2025?")
    assert "stored row for 2025-12" in page
