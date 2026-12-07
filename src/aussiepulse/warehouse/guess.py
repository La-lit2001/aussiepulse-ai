"""One labelled guess for the month after the latest comparison.

The guess is the latest index plus the last year-ago point change.
It is not an ABS number.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import psycopg

LABEL = "guess, not an ABS figure"
FOUR_PLACES = Decimal("0.0001")


@dataclass(frozen=True)
class NextMonthGuess:
    """A made-up next month, kept separate from the official index."""

    based_on_time_period: str
    guess_time_period: str
    based_on_index_value: Decimal
    index_change: Decimal
    guess_value: Decimal
    label: str


def month_after(month_start: date) -> date:
    """1 December 2025 becomes 1 January 2026."""

    if month_start.month == 12:
        return date(month_start.year + 1, 1, 1)
    return date(month_start.year, month_start.month + 1, 1)


def next_month_guess(month_start: date, index_value: Decimal, index_change: Decimal) -> NextMonthGuess:
    """Add the last year-ago change onto the latest index."""

    following = month_after(month_start)
    guess_value = (index_value + index_change).quantize(FOUR_PLACES)
    return NextMonthGuess(
        based_on_time_period=month_start.strftime("%Y-%m"),
        guess_time_period=following.strftime("%Y-%m"),
        based_on_index_value=index_value.quantize(FOUR_PLACES),
        index_change=index_change.quantize(FOUR_PLACES),
        guess_value=guess_value,
        label=LABEL,
    )


def latest_guess(database_url: str, sha256: str | None = None) -> NextMonthGuess | None:
    """Read the stored guess for one file. Return None when it is not there yet."""

    query = """
        SELECT
            guess.based_on_time_period,
            guess.guess_time_period,
            guess.based_on_index_value,
            guess.index_change,
            guess.guess_value,
            guess.label
        FROM gold.cpi_next_month_guess AS guess
        JOIN bronze.cpi_file AS file ON file.file_id = guess.file_id
    """
    parameters: tuple[str, ...] = ()
    if sha256 is not None:
        query += " WHERE file.sha256 = %s"
        parameters = (sha256,)
    query += " ORDER BY guess.guess_month_start DESC LIMIT 1"
    try:
        with psycopg.connect(database_url) as connection:
            record = connection.execute(query, parameters).fetchone()
    except (psycopg.errors.UndefinedTable, psycopg.errors.InvalidSchemaName):
        return None
    if record is None:
        return None
    return NextMonthGuess(
        based_on_time_period=record[0],
        guess_time_period=record[1],
        based_on_index_value=record[2],
        index_change=record[3],
        guess_value=record[4],
        label=record[5],
    )
