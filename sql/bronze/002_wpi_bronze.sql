-- Wage Price Index bronze is separate from CPI bronze.
-- A wage row must never land in bronze.cpi_row.

CREATE SCHEMA IF NOT EXISTS bronze;

CREATE TABLE IF NOT EXISTS bronze.wpi_file (
    file_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_name text NOT NULL,
    series_id text NOT NULL,
    source_url text NOT NULL,
    sha256 text NOT NULL UNIQUE,
    downloaded_at timestamptz NOT NULL,
    byte_count integer NOT NULL,
    ingested_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS bronze.wpi_row (
    row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    file_id bigint NOT NULL REFERENCES bronze.wpi_file (file_id),
    source_row_number integer NOT NULL,
    raw_line text NOT NULL,
    time_period text,
    obs_value text,
    region text,
    index_name text,
    frequency text,
    UNIQUE (file_id, source_row_number)
);
