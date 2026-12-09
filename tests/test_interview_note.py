"""The spoken note must keep the five layers and the checked numbers."""

from pathlib import Path

NOTE = Path(__file__).resolve().parents[1] / "docs" / "interview.md"


def test_the_note_walks_from_the_file_to_the_forecast_error():
    text = NOTE.read_text(encoding="utf-8")
    bronze = text.find("**Bronze.**")
    silver = text.find("**Silver.**")
    gold = text.find("**Gold.**")
    guess = text.find("**Guess.**")
    error = text.find("**Error.**")
    assert 0 <= bronze < silver < gold < guess < error
    assert "100.97" in text
    assert "3.7612%" in text
    assert "104.6300" in text
    assert "0.4700" in text
    assert "not an ABS figure" in text
