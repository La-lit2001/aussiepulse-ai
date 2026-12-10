"""Download one ABS Wage Price Index series.

The file is saved unchanged, in its own folder. It is not the CPI file.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from aussiepulse.ingest.cpi import download_bytes, parse_cpi_csv, save_bronze

LOGGER = logging.getLogger("aussiepulse.ingest.wpi")

# Total hourly rates of pay excluding bonuses, private and public,
# all industries, original, Australia, quarterly index numbers.
WPI_SERIES_URL = (
    "https://data.api.abs.gov.au/rest/data/ABS,WPI,1.2.0/"
    "1.THRPEB.7.TOT.10.AUS.Q?startPeriod=2020-Q1&format=csvfilewithlabels"
)
SOURCE_NAME = "Australian Bureau of Statistics"
SERIES_ID = "ABS,WPI,1.2.0/1.THRPEB.7.TOT.10.AUS.Q"


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    root = Path(__file__).resolve().parents[3]
    destination = root / "data" / "bronze" / "wpi" / "wpi_australia_total_hourly_original.csv"
    payload = download_bytes(WPI_SERIES_URL)
    observations = parse_cpi_csv(payload.decode("utf-8"))
    ordered = sorted(observations, key=lambda item: item.time_period)
    manifest = save_bronze(destination, payload, WPI_SERIES_URL)
    manifest["source_name"] = SOURCE_NAME
    manifest["series_id"] = SERIES_ID
    manifest["source_url"] = WPI_SERIES_URL
    destination.with_name("manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"rows={len(ordered)}")
    print(f"earliest={ordered[0].time_period}:{ordered[0].value}")
    print(f"latest={ordered[-1].time_period}:{ordered[-1].value}")
    print(f"sha256={manifest['sha256']}")
    print(f"file={destination}")


if __name__ == "__main__":
    main()
