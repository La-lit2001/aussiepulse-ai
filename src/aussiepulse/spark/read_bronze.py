"""Read the saved CPI file with Spark and find one month.

Spark does not change the file and it does not write to PostgreSQL.
It only answers: what number is stored for December 2025?
"""

from __future__ import annotations

import sys
import tempfile
from decimal import Decimal
from pathlib import Path

from pyspark.sql import SparkSession

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CSV = ROOT / "data" / "bronze" / "cpi" / "cpi_australia_all_groups_monthly.csv"
DECEMBER_2025 = "2025-12"


def december_2025_index(csv_path: Path) -> Decimal:
    """Return the OBS_VALUE text for 2025-12, as an exact decimal."""

    if not csv_path.is_file():
        raise FileNotFoundError(f"CPI file not found: {csv_path}")

    warehouse = tempfile.mkdtemp(prefix="aussiepulse-spark-")
    spark = (
        SparkSession.builder.master("local[1]")
        .appName("aussiepulse-bronze-check")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.sql.warehouse.dir", warehouse)
        .config("spark.driver.extraJavaOptions", f"-Dderby.system.home={warehouse}")
        .getOrCreate()
    )
    try:
        frame = spark.read.option("header", True).option("inferSchema", False).csv(str(csv_path))
        missing = {"TIME_PERIOD", "OBS_VALUE"}.difference(frame.columns)
        if missing:
            raise ValueError(f"CPI file is missing columns: {sorted(missing)}")
        values = [
            row["OBS_VALUE"]
            for row in frame.filter(frame["TIME_PERIOD"] == DECEMBER_2025).select("OBS_VALUE").collect()
        ]
    finally:
        spark.stop()

    if len(values) != 1 or values[0] in (None, ""):
        raise ValueError("December 2025 is not one stored number in this file. I will not guess it.")
    return Decimal(str(values[0]).strip())


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CSV
    value = december_2025_index(path)
    print(f"2025-12={value}")


if __name__ == "__main__":
    main()
