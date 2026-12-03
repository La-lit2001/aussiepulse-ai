"""Spark must read December 2025 as 100.97 from the raw file."""

from decimal import Decimal
from pathlib import Path

import pytest

FIXTURE = Path(__file__).parent / "fixtures" / "cpi_two_decembers.csv"

pytest.importorskip("pyspark")


def test_spark_reads_december_2025_as_100_97():
    from aussiepulse.spark.read_bronze import december_2025_index

    assert december_2025_index(FIXTURE) == Decimal("100.97")


def test_spark_refuses_a_file_without_december_2025(tmp_path):
    from aussiepulse.spark.read_bronze import december_2025_index

    other = tmp_path / "one_month.csv"
    other.write_text(Path(__file__).parent.joinpath("fixtures", "cpi_two_months.csv").read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ValueError, match="will not guess"):
        december_2025_index(other)
