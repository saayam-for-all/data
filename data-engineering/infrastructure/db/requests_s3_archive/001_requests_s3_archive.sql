-- Issue #416: Incremental archival of public.requests to S3.
--
-- This migration creates only archive metadata objects and an export function.
-- The archival job reads public.requests with SELECT statements only.
--
-- Issue #652 (Task 8) turns the exported file into the full fidelity backup
-- copy: every request, the six lookup tables joined in with LEFT JOIN, both the
-- id and the readable label present, nothing hashed, masked or dropped. Task 9
-- (#653) reads this copy to produce the de-identified stakeholder copy, so this
-- file is the fallback once rows start being deleted from Aurora and anything
-- missing from it is gone permanently.
--
-- Everything #652 added or changed is marked `#652:`.

CREATE SCHEMA IF NOT EXISTS archive;

CREATE EXTENSION IF NOT EXISTS aws_s3 CASCADE;

CREATE TABLE IF NOT EXISTS archive.requests_s3_watermark (
    watermark_id boolean PRIMARY KEY DEFAULT true,
    last_successful_watermark timestamp without time zone NOT NULL DEFAULT '-infinity'::timestamp,
    last_successful_run_id bigint,
    updated_at timestamp with time zone NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT requests_s3_watermark_singleton CHECK (watermark_id)
);

INSERT INTO archive.requests_s3_watermark (watermark_id)
VALUES (true)
ON CONFLICT (watermark_id) DO NOTHING;

CREATE TABLE IF NOT EXISTS archive.requests_s3_runs (
    run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at timestamp with time zone NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamp with time zone,
    status text NOT NULL CHECK (status IN ('running', 'success', 'failed', 'skipped')),
    watermark_start timestamp without time zone NOT NULL,
    watermark_end timestamp without time zone NOT NULL,
    s3_bucket text NOT NULL,
    s3_region text NOT NULL,
    s3_prefix text NOT NULL,
    source_row_count bigint NOT NULL DEFAULT 0,
    uploaded_row_count bigint NOT NULL DEFAULT 0,
    uploaded_file_count bigint NOT NULL DEFAULT 0,
    uploaded_bytes bigint NOT NULL DEFAULT 0,
    error_message text,
    CHECK (watermark_end >= watermark_start)
);

CREATE INDEX IF NOT EXISTS idx_requests_s3_runs_started_at
    ON archive.requests_s3_runs (started_at DESC);

CREATE TABLE IF NOT EXISTS archive.requests_s3_run_files (
    run_file_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id bigint NOT NULL REFERENCES archive.requests_s3_runs (run_id),
    partition_date date NOT NULL,
    s3_key text NOT NULL,
    source_row_count bigint NOT NULL,
    uploaded_row_count bigint NOT NULL DEFAULT 0,
    uploaded_file_count bigint NOT NULL DEFAULT 0,
    uploaded_bytes bigint NOT NULL DEFAULT 0,
    created_at timestamp with time zone NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE IF NOT EXISTS archive.requests_s3_config (
    config_id boolean PRIMARY KEY DEFAULT true,
    s3_bucket text NOT NULL,
    s3_region text NOT NULL,
    s3_prefix text NOT NULL DEFAULT 'requests',
    kms_key_id text,
    enabled boolean NOT NULL DEFAULT true,
    updated_at timestamp with time zone NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT requests_s3_config_singleton CHECK (config_id),
    CONSTRAINT requests_s3_bucket_not_placeholder CHECK (s3_bucket <> '<replace-with-request-archive-bucket>'),
    CONSTRAINT requests_s3_region_not_placeholder CHECK (s3_region <> '<replace-with-aws-region>')
);

-- #652: the export query, as one named template with four placeholders.
--
-- It lives in its own function rather than inline in the export so that there
-- is a single source of truth a test can extract and execute verbatim. Nothing
-- can drift between the query that ships and the query that was verified.
--
-- Column order is deliberate. The 22 columns of public.requests come first, in
-- their declared ordinal order, so the leading columns of the CSV still line up
-- with `COPY requests FROM` - which is the entire point of a restore copy. The
-- six readable labels are appended after them. Criterion 2 asks only that both
-- the id and the label are present, and both are, in the same file.
--
-- Three things in here are load-bearing:
--
--   1. Every join is a LEFT JOIN. All six references are NOT NULL and
--      FK-enforced today, so an INNER JOIN would return the same rows and the
--      change would look harmless. It is not: for a backup, a join that
--      silently returns fewer rows is the worst available failure, and the
--      count check below is what would catch it in production.
--   2. public.users is NOT joined, per criterion 3. The three user id columns
--      are exported as-is. #573 measured 218 of 221 requests with a null
--      lead_volunteer_id in dev, so an inner join there would have returned 3
--      rows and "the row count would look small rather than wrong".
--   3. Only r.last_updated_at is selected. All seven tables have a column of
--      that name, and selecting a lookup's as well would emit two identically
--      named columns into the CSV header.
--
-- public.help_categories_map is deliberately absent. #573's DDL says outright
-- that it is the category tree and NOT a join table for requests, which join
-- straight to help_categories.cat_id. Joining through it fans each request out
-- into one row per child category and inflates the row count.
--
-- Comments are kept outside the template on purpose: the completeness check
-- below scans this text for `r.<column>` and a comment mentioning one would
-- register as a false match.
CREATE OR REPLACE FUNCTION archive.requests_backup_export_query_template()
RETURNS text
LANGUAGE sql
IMMUTABLE
AS $fn$
SELECT $template$
SELECT
    r.req_id,
    r.creator_id,
    r.beneficiary_id,
    r.lead_volunteer_id,
    r.req_cat_id,
    r.req_for_id,
    r.req_islead_id,
    r.req_type_id,
    r.req_priority_id,
    r.req_status_id,
    r.req_subj,
    r.req_desc,
    r.req_doc_link,
    r.audio_req_desc,
    r.deletion_reason,
    r.req_loc,
    r.created_loc,
    r.iscalamity,
    r.to_public,
    r.submission_date,
    r.serviced_date,
    r.last_updated_at,
    hc.cat_name,
    rf.req_for,
    ril.req_islead,
    rt.req_type,
    rp.req_priority,
    rs.req_status
FROM public.requests r
LEFT JOIN public.help_categories    hc  ON hc.cat_id          = r.req_cat_id
LEFT JOIN public.request_for        rf  ON rf.req_for_id      = r.req_for_id
LEFT JOIN public.request_isleadvol  ril ON ril.req_islead_id  = r.req_islead_id
LEFT JOIN public.request_types      rt  ON rt.req_type_id     = r.req_type_id
LEFT JOIN public.request_priorities rp  ON rp.req_priority_id = r.req_priority_id
LEFT JOIN public.request_statuses   rs  ON rs.req_status_id   = r.req_status_id
WHERE r.last_updated_at >  {window_start}
  AND r.last_updated_at <= {window_end}
  AND r.last_updated_at >= {partition_start}
  AND r.last_updated_at <  {partition_end}
ORDER BY r.last_updated_at, r.req_id
$template$;
$fn$;

-- #652: one window bound, rendered for use in an S3 key.
--
-- No ':' or '+', so the key needs no escaping. '-infinity' is the watermark's
-- starting value and has no calendar rendering, so it gets a word.
--
-- Each to_char template is a separate call with no quoted literal inside it, so
-- that no pattern can be read across a boundary it was not meant to span -
-- 'MISSUS' in one template invites exactly that question, and the answer should
-- not have to be looked up.
--
-- NULL returns a word rather than NULL because the caller concatenates this
-- into concat_ws, which drops NULL arguments silently. A key with no window
-- segment is the layout that lets one window overwrite another's file, so a
-- visibly wrong segment is much safer than a missing one.
CREATE OR REPLACE FUNCTION archive.requests_backup_window_token(
    p_bound timestamp without time zone
)
RETURNS text
LANGUAGE sql
IMMUTABLE
AS $fn$
    SELECT CASE
        WHEN p_bound IS NULL THEN 'null'
        WHEN p_bound = '-infinity'::timestamp THEN 'beginning'
        WHEN p_bound = 'infinity'::timestamp THEN 'end'
        ELSE to_char(p_bound, 'YYYYMMDD')
             || 'T'
             || to_char(p_bound, 'HH24MISS')
             || to_char(p_bound, 'US')
    END;
$fn$;

-- #652: the S3 key for one partition of one window. Takes no run id.
--
-- Criterion 5 asks that re-running the same window produce the same file rather
-- than a duplicate. AWS documents that query_export_to_s3 overwrites an object
-- that already exists at the key, so a key derived only from the window and the
-- partition gives that for free: same window, same key, same bytes overwritten
-- in place. The run id used to sit in this path, which made every re-run write
-- a second object.
--
-- The window segment cannot simply be deleted, and this is the part to read
-- before "simplifying" it away. The partition day comes from last_updated_at
-- but the window is arbitrary, so two different windows routinely cover the
-- same day. A run covering (W0, Monday 12:00] writes Monday's file; the next
-- run covering (Monday 12:00, Tuesday 12:00] also holds rows updated Monday
-- afternoon, and without the window in the key it would overwrite Monday's file
-- and destroy the morning's rows. Permanently, in the copy of record.
CREATE OR REPLACE FUNCTION archive.requests_backup_s3_key(
    p_s3_prefix text,
    p_partition_date date,
    p_window_start timestamp without time zone,
    p_window_end timestamp without time zone
)
RETURNS text
LANGUAGE sql
IMMUTABLE
AS $fn$
    SELECT concat_ws(
        '/',
        trim(both '/' FROM COALESCE(NULLIF(btrim(p_s3_prefix), ''), 'requests')),
        'last_updated_year=' || to_char(p_partition_date, 'YYYY'),
        'last_updated_month=' || to_char(p_partition_date, 'MM'),
        'last_updated_day=' || to_char(p_partition_date, 'DD'),
        'window=' || archive.requests_backup_window_token(p_window_start)
                  || '_'
                  || archive.requests_backup_window_token(p_window_end),
        'requests.csv'
    );
$fn$;

-- #652: refuse to export a backup that is missing a source column.
--
-- "A complete, unmodified copy" and "anything removed here is gone permanently"
-- together mean an incomplete file is worse than no file. This is not a
-- hypothetical: data-analytics/sql/requests.csv was exported from this same
-- table with 21 columns while #573's schema declares 22, missing created_loc.
-- Without this check the next ALTER TABLE ... ADD COLUMN would be excluded from
-- every backup, silently and forever.
--
-- It fails closed, which is safe precisely because a failed run leaves the
-- watermark untouched: the next run covers the gap once a human has decided how
-- the new column should be archived.
--
-- Only the select list is scanned, not the whole template. A column named in a
-- join condition but dropped from the select list is absent from the file, and
-- scanning the whole text would call that complete. The match is a word-bounded
-- regex rather than LIKE so that r.req_desc cannot satisfy itself from inside a
-- hypothetical r.req_description.
CREATE OR REPLACE FUNCTION archive.assert_requests_backup_columns_complete()
RETURNS void
LANGUAGE plpgsql
STABLE
AS $fn$
DECLARE
    v_select_list text := split_part(
        archive.requests_backup_export_query_template(),
        'FROM public.requests',
        1
    );
    v_missing text;
BEGIN
    SELECT string_agg(c.column_name, ', ' ORDER BY c.ordinal_position)
    INTO v_missing
    FROM information_schema.columns c
    WHERE c.table_schema = 'public'
      AND c.table_name = 'requests'
      AND v_select_list !~ ('\mr\.' || c.column_name || '\M');

    IF v_missing IS NOT NULL THEN
        RAISE EXCEPTION 'requests backup export is missing source column(s): %', v_missing
            USING HINT = 'Add them to archive.requests_backup_export_query_template().';
    END IF;
END;
$fn$;

-- #652: the 5-argument signature is dropped before the replacement is created.
-- CREATE OR REPLACE cannot add a parameter, so without this the new 6-argument
-- form would be an overload and every existing 4-argument call - including
-- export_requests_to_s3_from_config() below - would become ambiguous.
DROP FUNCTION IF EXISTS archive.export_requests_to_s3(
    text, text, text, text, timestamp without time zone
);

CREATE OR REPLACE FUNCTION archive.export_requests_to_s3(
    p_s3_bucket text,
    p_s3_region text,
    p_s3_prefix text DEFAULT 'requests',
    p_kms_key_id text DEFAULT NULL,
    p_watermark_end timestamp without time zone DEFAULT (clock_timestamp() AT TIME ZONE 'UTC'),
    -- #652: appended last so that existing positional callers are unaffected.
    -- NULL means the incremental run: read the start from the watermark table
    -- and advance it on success, exactly as before. A value means an explicit
    -- re-run of a stated window, which is what criterion 5 requires - the
    -- window could not previously be named at all, so a past window could never
    -- be re-run.
    p_watermark_start timestamp without time zone DEFAULT NULL
)
RETURNS SETOF archive.requests_s3_runs
LANGUAGE plpgsql
AS $$
DECLARE
    v_run_id bigint;
    v_watermark_start timestamp without time zone;
    v_watermark_end timestamp without time zone := p_watermark_end;
    v_partition_start timestamp without time zone;
    v_partition_end timestamp without time zone;
    v_partition_date date;
    v_first_updated_at timestamp without time zone;
    v_last_updated_at timestamp without time zone;
    v_s3_key text;
    v_export_query text;
    v_copy_options text := 'FORMAT CSV, HEADER TRUE, ENCODING ''UTF8''';
    v_source_rows bigint := 0;
    v_partition_rows bigint := 0;
    v_rows_uploaded bigint := 0;
    v_files_uploaded bigint := 0;
    v_bytes_uploaded bigint := 0;
    v_total_rows_uploaded bigint := 0;
    v_total_files_uploaded bigint := 0;
    v_total_bytes_uploaded bigint := 0;
    -- #652
    v_explicit_window boolean := p_watermark_start IS NOT NULL;
    v_backup_bucket text;
BEGIN
    IF p_s3_bucket IS NULL OR btrim(p_s3_bucket) = '' THEN
        RAISE EXCEPTION 'p_s3_bucket is required';
    END IF;

    IF p_s3_region IS NULL OR btrim(p_s3_region) = '' THEN
        RAISE EXCEPTION 'p_s3_region is required';
    END IF;

    -- #652 criterion 6, writes to the backup bucket only. The configured bucket
    -- is the backup bucket, so refusing any other argument leaves no call that
    -- can reach a different one. Checked here rather than left to the IAM
    -- policy so that a wrong bucket fails loudly instead of as an access error
    -- halfway through a partition loop.
    SELECT s3_bucket
    INTO v_backup_bucket
    FROM archive.requests_s3_config
    WHERE config_id = true;

    IF v_backup_bucket IS NULL THEN
        RAISE EXCEPTION 'archive.requests_s3_config is not configured'
            USING HINT = 'The backup bucket is named there, and is the only bucket this export writes to.';
    END IF;

    IF p_s3_bucket <> v_backup_bucket THEN
        RAISE EXCEPTION 'requests backup export refuses bucket %: the configured backup bucket is %',
            p_s3_bucket,
            v_backup_bucket;
    END IF;

    -- #652: concat_ws() drops NULL arguments silently, so a null bound would
    -- yield a key with no window segment - precisely the layout that lets one
    -- window overwrite another's file.
    IF p_watermark_end IS NULL THEN
        RAISE EXCEPTION 'p_watermark_end is required';
    END IF;

    IF NOT pg_try_advisory_xact_lock(hashtext('archive.export_requests_to_s3')) THEN
        -- #652: an explicit window names its own start, so only an incremental
        -- run has to read one from the watermark table.
        IF v_explicit_window THEN
            v_watermark_start := p_watermark_start;
        ELSE
            SELECT last_successful_watermark
            INTO v_watermark_start
            FROM archive.requests_s3_watermark
            WHERE watermark_id = true;
        END IF;

        INSERT INTO archive.requests_s3_runs (
            status,
            watermark_start,
            watermark_end,
            s3_bucket,
            s3_region,
            s3_prefix,
            error_message,
            finished_at
        )
        VALUES (
            'skipped',
            v_watermark_start,
            v_watermark_end,
            p_s3_bucket,
            p_s3_region,
            p_s3_prefix,
            'Another requests S3 archive run is already active.',
            clock_timestamp()
        )
        RETURNING run_id INTO v_run_id;

        RETURN QUERY
            SELECT *
            FROM archive.requests_s3_runs
            WHERE run_id = v_run_id;
        RETURN;
    END IF;

    -- #652: the window is whatever the caller named, or the next incremental one
    -- when they named nothing. The watermark row is locked only on the
    -- incremental path, because an explicit re-run never writes it.
    IF v_explicit_window THEN
        v_watermark_start := p_watermark_start;
    ELSE
        SELECT last_successful_watermark
        INTO v_watermark_start
        FROM archive.requests_s3_watermark
        WHERE watermark_id = true
        FOR UPDATE;
    END IF;

    IF v_watermark_end <= v_watermark_start THEN
        RAISE EXCEPTION 'watermark_end (%) must be greater than watermark_start (%)',
            v_watermark_end,
            v_watermark_start;
    END IF;

    INSERT INTO archive.requests_s3_runs (
        status,
        watermark_start,
        watermark_end,
        s3_bucket,
        s3_region,
        s3_prefix
    )
    VALUES (
        'running',
        v_watermark_start,
        v_watermark_end,
        p_s3_bucket,
        p_s3_region,
        COALESCE(NULLIF(btrim(p_s3_prefix), ''), 'requests')
    )
    RETURNING run_id INTO v_run_id;

    BEGIN
        -- #652: inside the block, so that a column the backup would have
        -- dropped is recorded in the run log as a failure with its name rather
        -- than escaping to the caller.
        PERFORM archive.assert_requests_backup_columns_complete();

        SELECT count(*), min(last_updated_at), max(last_updated_at)
        INTO v_source_rows, v_first_updated_at, v_last_updated_at
        FROM public.requests
        WHERE last_updated_at > v_watermark_start
          AND last_updated_at <= v_watermark_end;

        IF v_source_rows > 0 THEN
            FOR v_partition_start IN
                SELECT generate_series(
                    date_trunc('day', v_first_updated_at),
                    date_trunc('day', v_last_updated_at),
                    interval '1 day'
                )::timestamp without time zone
            LOOP
                v_partition_end := v_partition_start + interval '1 day';
                v_partition_date := v_partition_start::date;

                SELECT count(*)
                INTO v_partition_rows
                FROM public.requests
                WHERE last_updated_at > v_watermark_start
                  AND last_updated_at <= v_watermark_end
                  AND last_updated_at >= v_partition_start
                  AND last_updated_at < v_partition_end;

                IF v_partition_rows = 0 THEN
                    CONTINUE;
                END IF;

                -- #652: keyed on the window, not on this run. Note that
                -- v_run_id is deliberately not an argument here.
                v_s3_key := archive.requests_backup_s3_key(
                    p_s3_prefix,
                    v_partition_date,
                    v_watermark_start,
                    v_watermark_end
                );

                -- #652: the joined backup query, from the one template. The
                -- bounds are timestamps from this function's own variables
                -- rather than caller text, and quote_literal renders each one
                -- as a valid literal regardless.
                v_export_query := archive.requests_backup_export_query_template();
                v_export_query := replace(v_export_query, '{window_start}', quote_literal(v_watermark_start));
                v_export_query := replace(v_export_query, '{window_end}', quote_literal(v_watermark_end));
                v_export_query := replace(v_export_query, '{partition_start}', quote_literal(v_partition_start));
                v_export_query := replace(v_export_query, '{partition_end}', quote_literal(v_partition_end));

                SELECT rows_uploaded, files_uploaded, bytes_uploaded
                INTO v_rows_uploaded, v_files_uploaded, v_bytes_uploaded
                FROM aws_s3.query_export_to_s3(
                    v_export_query,
                    aws_commons.create_s3_uri(p_s3_bucket, v_s3_key, p_s3_region),
                    v_copy_options,
                    p_kms_key_id
                );

                INSERT INTO archive.requests_s3_run_files (
                    run_id,
                    partition_date,
                    s3_key,
                    source_row_count,
                    uploaded_row_count,
                    uploaded_file_count,
                    uploaded_bytes
                )
                VALUES (
                    v_run_id,
                    v_partition_date,
                    v_s3_key,
                    v_partition_rows,
                    v_rows_uploaded,
                    v_files_uploaded,
                    v_bytes_uploaded
                );

                v_total_rows_uploaded := v_total_rows_uploaded + COALESCE(v_rows_uploaded, 0);
                v_total_files_uploaded := v_total_files_uploaded + COALESCE(v_files_uploaded, 0);
                v_total_bytes_uploaded := v_total_bytes_uploaded + COALESCE(v_bytes_uploaded, 0);
            END LOOP;
        END IF;

        IF v_source_rows <> v_total_rows_uploaded THEN
            RAISE EXCEPTION 'requests S3 archive count mismatch: source %, uploaded %',
                v_source_rows,
                v_total_rows_uploaded;
        END IF;

        -- #652: an explicit re-run must leave the watermark alone. The window it
        -- was given may be a historical one, and moving the watermark backwards
        -- would re-archive everything after it while moving it forwards would
        -- skip rows that were never exported. Replaying a window is inert.
        IF NOT v_explicit_window THEN
            UPDATE archive.requests_s3_watermark
            SET last_successful_watermark = v_watermark_end,
                last_successful_run_id = v_run_id,
                updated_at = clock_timestamp()
            WHERE watermark_id = true;
        END IF;

        UPDATE archive.requests_s3_runs
        SET status = 'success',
            finished_at = clock_timestamp(),
            source_row_count = v_source_rows,
            uploaded_row_count = v_total_rows_uploaded,
            uploaded_file_count = v_total_files_uploaded,
            uploaded_bytes = v_total_bytes_uploaded
        WHERE run_id = v_run_id;
    EXCEPTION WHEN OTHERS THEN
        UPDATE archive.requests_s3_runs
        SET status = 'failed',
            finished_at = clock_timestamp(),
            source_row_count = v_source_rows,
            uploaded_row_count = v_total_rows_uploaded,
            uploaded_file_count = v_total_files_uploaded,
            uploaded_bytes = v_total_bytes_uploaded,
            error_message = SQLERRM
        WHERE run_id = v_run_id;
    END;

    RETURN QUERY
        SELECT *
        FROM archive.requests_s3_runs
        WHERE run_id = v_run_id;
END;
$$;

CREATE OR REPLACE FUNCTION archive.export_requests_to_s3_from_config()
RETURNS SETOF archive.requests_s3_runs
LANGUAGE plpgsql
AS $$
DECLARE
    v_config archive.requests_s3_config%ROWTYPE;
BEGIN
    SELECT *
    INTO v_config
    FROM archive.requests_s3_config
    WHERE config_id = true;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'archive.requests_s3_config is not configured';
    END IF;

    IF NOT v_config.enabled THEN
        RAISE EXCEPTION 'archive.requests_s3_config is disabled';
    END IF;

    RETURN QUERY
        SELECT *
        FROM archive.export_requests_to_s3(
            v_config.s3_bucket,
            v_config.s3_region,
            v_config.s3_prefix,
            v_config.kms_key_id
        );
END;
$$;
