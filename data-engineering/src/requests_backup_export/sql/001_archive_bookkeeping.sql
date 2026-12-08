-- Bookkeeping for the full-fidelity requests backup export (issue #652).
-- Separate from archive.requests_s3_* used by the #416 pg_cron export.
--
-- The archival role needs SELECT on application tables, and SELECT/INSERT/UPDATE
-- on these two tables. It deliberately does not have DELETE.
--
-- Watermark is keyed on (source_table, stream). This export uses stream='backup'
-- so it does not share progress with any earlier 'main' stream rows.

CREATE TABLE IF NOT EXISTS archive_watermark (
    source_table varchar(100) NOT NULL,
    stream varchar(50) NOT NULL,
    last_value_at timestamp(6),
    last_run_at timestamp(6),
    PRIMARY KEY (source_table, stream)
);

CREATE TABLE IF NOT EXISTS archive_run_log (
    run_id bigserial PRIMARY KEY,
    invocation_id varchar(100),
    source_table varchar(100),
    stream varchar(50),
    started_at timestamp(6),
    finished_at timestamp(6),
    range_from timestamp(6),
    range_to timestamp(6),
    s3_key varchar(500),
    source_rows bigint,
    rows_written bigint,
    bytes_written bigint,
    columns_dropped integer,
    columns_masked integer,
    status varchar(30),
    error_message text,
    triggered_by varchar(50)
);

CREATE INDEX IF NOT EXISTS idx_archive_run_log_status_run_id
    ON archive_run_log (status, run_id DESC);

-- Seed the backup stream so the first run has a row to FOR UPDATE.
INSERT INTO archive_watermark (source_table, stream, last_value_at)
VALUES ('requests', 'backup', NULL)
ON CONFLICT (source_table, stream) DO NOTHING;
