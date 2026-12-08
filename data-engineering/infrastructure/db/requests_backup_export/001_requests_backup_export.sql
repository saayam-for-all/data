-- Issue #652 (Task 8): bookkeeping for the full-fidelity requests backup.
--
-- Separate from archive.requests_s3_config / requests_s3_runs
-- (data-engineering/infrastructure/db/requests_s3_archive/001_requests_s3_archive.sql):
-- that pipeline is the regular incremental archive (#416), partitioned by
-- day with many files per run. This one is a single deterministic file per
-- window, written to a different, deny-by-default backup bucket with no
-- lifecycle expiration (per issue #652's own wording).
--
-- This migration only creates bookkeeping tables. The export itself runs
-- as a Lambda (../../../src/requests_backup_export/lambda_function.py),
-- not as a Postgres function, so there is no aws_s3 extension dependency
-- here.

CREATE SCHEMA IF NOT EXISTS archive;

CREATE TABLE IF NOT EXISTS archive.requests_backup_watermark (
    watermark_id               boolean PRIMARY KEY DEFAULT true,
    last_successful_watermark timestamp without time zone NOT NULL DEFAULT '-infinity'::timestamp,
    last_successful_run_id    bigint,
    updated_at                 timestamp with time zone NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT requests_backup_watermark_singleton CHECK (watermark_id)
);

INSERT INTO archive.requests_backup_watermark (watermark_id)
VALUES (true)
ON CONFLICT (watermark_id) DO NOTHING;

CREATE TABLE IF NOT EXISTS archive.requests_backup_runs (
    run_id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at         timestamp with time zone NOT NULL DEFAULT clock_timestamp(),
    finished_at        timestamp with time zone,
    status             text NOT NULL CHECK (status IN ('running', 'success', 'failed')),
    watermark_start    timestamp without time zone NOT NULL,
    watermark_end      timestamp without time zone NOT NULL,
    s3_bucket          text NOT NULL,
    s3_key             text,
    source_row_count   bigint NOT NULL DEFAULT 0,
    uploaded_row_count bigint NOT NULL DEFAULT 0,
    error_message      text,
    CHECK (watermark_end >= watermark_start)
);

CREATE INDEX IF NOT EXISTS idx_requests_backup_runs_started_at
    ON archive.requests_backup_runs (started_at DESC);

CREATE TABLE IF NOT EXISTS archive.requests_backup_config (
    config_id   boolean PRIMARY KEY DEFAULT true,
    s3_bucket   text NOT NULL,
    s3_region   text NOT NULL,
    s3_prefix   text NOT NULL DEFAULT 'backup',
    kms_key_id  text,
    enabled     boolean NOT NULL DEFAULT true,
    updated_at  timestamp with time zone NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT requests_backup_config_singleton CHECK (config_id),
    CONSTRAINT requests_backup_bucket_not_placeholder CHECK (s3_bucket <> '<replace-with-backup-bucket>'),
    CONSTRAINT requests_backup_region_not_placeholder CHECK (s3_region <> '<replace-with-aws-region>')
);
