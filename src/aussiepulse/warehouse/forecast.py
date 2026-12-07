"""Compare an earlier guess with the real index from a later file.

The result is real minus guess. It is not an ABS number.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import psycopg

LABEL = "forecast error, not an ABS figure"
FOUR_PLACES = Decimal("0.0001")


@dataclass(frozen=True)
class ForecastError:
    """How far an earlier guess was from a later official index."""

    guess_time_period: str
    guess_value: Decimal
    actual_index_value: Decimal
    error_value: Decimal
    label: str


def forecast_error(guess_value: Decimal, actual_index_value: Decimal) -> Decimal:
    """Return the real index minus the guess, to 4 decimal places."""

    return (actual_index_value - guess_value).quantize(FOUR_PLACES)


def latest_forecast_error(database_url: str, sha256: str | None = None) -> ForecastError | None:
    """Read one stored error. A checksum limit keeps it on the later file."""

    query = """
        SELECT
            error.guess_time_period,
            error.guess_value,
            error.actual_index_value,
            error.error_value,
            error.label
        FROM gold.cpi_forecast_error AS error
        JOIN bronze.cpi_file AS actual_file ON actual_file.file_id = error.actual_file_id
    """
    parameters: tuple[str, ...] = ()
    if sha256 is not None:
        query += " WHERE actual_file.sha256 = %s"
        parameters = (sha256,)
    query += " ORDER BY error.guess_month_start DESC, actual_file.ingested_at DESC LIMIT 1"
    try:
        with psycopg.connect(database_url) as connection:
            record = connection.execute(query, parameters).fetchone()
    except (psycopg.errors.UndefinedTable, psycopg.errors.InvalidSchemaName):
        return None
    if record is None:
        return None
    return ForecastError(
        guess_time_period=record[0],
        guess_value=record[1],
        actual_index_value=record[2],
        error_value=record[3],
        label=record[4],
    )
