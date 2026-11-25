"""Answer a price question from the stored rows only.

If the month is not in the table, the answer says so. It does not
invent a number.
"""

from __future__ import annotations

import re

import psycopg

from aussiepulse.warehouse.build_gold import AnnualChange, latest_comparison

MONTH_NUMBERS = {
    "january": "01",
    "february": "02",
    "march": "03",
    "april": "04",
    "may": "05",
    "june": "06",
    "july": "07",
    "august": "08",
    "september": "09",
    "october": "10",
    "november": "11",
    "december": "12",
}


def asked_period(question: str) -> str | None:
    """Find the month the person asked about.

    Returns 'latest', a value such as '2025-12', or None when no month is named.
    """

    text = question.lower()
    if "latest" in text or "newest" in text:
        return "latest"
    numbered = re.search(r"(20\d{2})-(0[1-9]|1[0-2])", text)
    if numbered:
        return numbered.group(0)
    for name, number in MONTH_NUMBERS.items():
        named = re.search(rf"\b{name}\s+(20\d{{2}})\b", text)
        if named:
            return f"{named.group(1)}-{number}"
    return None


def _row_to_change(record) -> AnnualChange:
    return AnnualChange(
        silver_month_id=record[0],
        time_period=record[1],
        month_start=record[2],
        index_value=record[3],
        region=record[4],
        index_name=record[5],
        frequency=record[6],
        previous_time_period=record[7],
        previous_index_value=record[8],
        index_change=record[9],
        percent_change=record[10],
    )


def lookup_period(database_url: str, period: str, sha256: str | None) -> AnnualChange | None:
    """Read one stored month. A checksum limit keeps the answer on one file."""

    query = """
        SELECT
            change.silver_month_id,
            change.time_period,
            change.month_start,
            change.index_value,
            change.region,
            change.index_name,
            change.frequency,
            change.previous_time_period,
            change.previous_index_value,
            change.index_change,
            change.percent_change
        FROM gold.cpi_annual_change AS change
        JOIN bronze.cpi_file AS file ON file.file_id = change.file_id
        WHERE change.time_period = %s
    """
    parameters: list[str] = [period]
    if sha256 is not None:
        query += " AND file.sha256 = %s"
        parameters.append(sha256)
    query += " ORDER BY change.month_start DESC LIMIT 1"
    with psycopg.connect(database_url) as connection:
        record = connection.execute(query, parameters).fetchone()
    if record is None:
        return None
    return _row_to_change(record)


def sentence_for(change: AnnualChange) -> str:
    """Turn one stored row into a sentence that names the month."""

    if change.percent_change is None:
        return (
            f"In {change.time_period} the index was {change.index_value}. "
            "That month has no stored year-ago comparison, so I will not invent one."
        )
    return (
        f"In {change.time_period} the index was {change.index_value}. "
        f"In {change.previous_time_period} it was {change.previous_index_value}. "
        f"The change was {change.index_change} points, or {change.percent_change}%. "
        f"This answer uses only the stored row for {change.time_period}."
    )


def answer_question(database_url: str, question: str, sha256: str | None) -> str:
    """Answer from the gold table, or refuse."""

    period = asked_period(question)
    if period is None:
        return (
            "I can only answer from the stored months. "
            "Name a month, such as December 2025, or ask for the latest change."
        )
    try:
        if period == "latest":
            change = latest_comparison(database_url, sha256)
        else:
            change = lookup_period(database_url, period, sha256)
    except psycopg.Error:
        return "The stored tables are not ready yet. Run the daily pipeline first."
    if change is None:
        requested = "the latest month" if period == "latest" else period
        return f"{requested} is not in the stored table. I will not guess a number."
    return sentence_for(change)
