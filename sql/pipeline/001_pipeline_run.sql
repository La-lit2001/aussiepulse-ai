-- Each time the daily job runs, one row is written in this diary.
-- A failed download stays here, with the error words, so we can see it later.

CREATE SCHEMA IF NOT EXISTS pipeline;

CREATE TABLE IF NOT EXISTS pipeline.run (
    run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    status text NOT NULL,
    error_message text,
    sha256 text,
    months_stored integer,
    comparisons integer,
    CHECK (status IN ('running', 'success', 'failed'))
);
