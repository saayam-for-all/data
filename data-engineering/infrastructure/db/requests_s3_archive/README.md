# Requests S3 Archive Pipeline

Implements issue #416: copy rows from `public.requests` to S3 as partitioned CSV on a schedule, using PostgreSQL/RDS native `aws_s3` and `pg_cron`.

Issue #652 (Task 8) makes the exported file the **full fidelity backup copy**: every request, the six lookup tables joined in with `LEFT JOIN`, both the id and the readable label present, nothing hashed, masked or dropped. Task 9 (#653) reads that copy to produce the de-identified stakeholder copy. This file is the fallback once rows start being deleted from Aurora, so anything missing from it is gone permanently — which is why several things below fail closed rather than carrying on.

## What this adds

- `archive.requests_s3_watermark` stores the last successful `last_updated_at` watermark.
- `archive.requests_s3_runs` logs every run with source and uploaded row counts.
- `archive.requests_s3_run_files` logs each partition file exported to S3.
- `archive.export_requests_to_s3(...)` performs an incremental export, or a re-run of a named window.
- `archive.export_requests_to_s3_from_config()` is the scheduled wrapper.
- `002_schedule_pg_cron.sql` schedules the job weekly at 06:00 UTC on Sunday.
- `archive.requests_backup_export_query_template()` is the export query, in one place (#652).
- `archive.requests_backup_s3_key(...)` and `archive.requests_backup_window_token(...)` build the object key (#652).
- `archive.assert_requests_backup_columns_complete()` refuses to export an incomplete backup (#652).

The export job only reads `public.requests`. It does not delete, update, or insert rows in the source table.

## What the file contains

28 columns: the 22 columns of `public.requests` in their declared order, then the six readable labels.

| | Columns |
| --- | --- |
| `public.requests`, unchanged | `req_id`, `creator_id`, `beneficiary_id`, `lead_volunteer_id`, `req_cat_id`, `req_for_id`, `req_islead_id`, `req_type_id`, `req_priority_id`, `req_status_id`, `req_subj`, `req_desc`, `req_doc_link`, `audio_req_desc`, `deletion_reason`, `req_loc`, `created_loc`, `iscalamity`, `to_public`, `submission_date`, `serviced_date`, `last_updated_at` |
| joined labels | `cat_name`, `req_for`, `req_islead`, `req_type`, `req_priority`, `req_status` |

Source columns come first, in ordinal order, so the leading columns of the CSV still line up with `COPY requests FROM` — which is the point of a restore copy.

| Joined table | Request column | Lookup key | Label |
| --- | --- | --- | --- |
| `public.help_categories` | `req_cat_id` | `cat_id` | `cat_name` |
| `public.request_for` | `req_for_id` | `req_for_id` | `req_for` |
| `public.request_isleadvol` | `req_islead_id` | `req_islead_id` | `req_islead` |
| `public.request_types` | `req_type_id` | `req_type_id` | `req_type` |
| `public.request_priorities` | `req_priority_id` | `req_priority_id` | `req_priority` |
| `public.request_statuses` | `req_status_id` | `req_status_id` | `req_status` |

Three things about that list are deliberate:

- **`public.users` is not joined.** The three user id columns are exported as-is. #573 measured 218 of 221 dev requests with a null `lead_volunteer_id`, so an inner join there would have returned 3 rows and, as its DDL puts it, "the row count would look small rather than wrong".
- **`public.help_categories_map` is not involved.** #573's DDL says outright that it is the category tree and not a join table for requests, which join straight to `help_categories.cat_id`. Joining through it emits one row per child category and inflates the row count.
- **Only the request's `last_updated_at` is selected.** All seven tables have a column of that name, and taking a lookup's as well would put two identically named columns in the CSV header.

`req_loc` and `created_loc` are `geometry(Point,4326)` and export in their native lossless form. Task 3 (#578) owns the readable `POINT(lon lat)` representation and is still open; when it lands, the readable column should be *added* rather than substituted, because `ST_AsText` discards the SRID and this is the copy of record.

## S3 layout

Each run writes CSV files under partitions derived from `last_updated_at`:

```text
s3://<backup-bucket>/requests/
  last_updated_year=YYYY/
    last_updated_month=MM/
      last_updated_day=DD/
        window=<start>_<end>/
          requests.csv
```

Each window bound is rendered `YYYYMMDD'T'HH24MISS` plus microseconds, with the watermark's initial `-infinity` rendered `beginning`. There is no `:` or `+`, so the key needs no escaping. A first run therefore writes something like:

```text
requests/last_updated_year=2026/last_updated_month=11/last_updated_day=01/window=beginning_20261108T060000123456/requests.csv
```

**Read this before simplifying the `window=` segment away.** It replaced a `run_id=<run_id>` segment, which meant every re-run of a window wrote a second object — the duplicate acceptance criterion 5 forbids. But the segment cannot simply be deleted either, and deleting it would be worse than the problem it solves. The partition day comes from `last_updated_at` while the window is arbitrary, so two different windows routinely cover the same day. A run covering `(W0, Monday 12:00]` writes Monday's file; the next run, covering `(Monday 12:00, Tuesday 12:00]`, also holds rows updated Monday afternoon and would overwrite Monday's file, destroying the morning's rows permanently. Keying on the window gives both properties: identical for a re-run, distinct for a different window.

If a request is updated after it was already archived, the next successful run exports the current row again because the watermark is based on `last_updated_at`.

## Re-running a window

AWS documents that `aws_s3.query_export_to_s3` overwrites an object that already exists at the key. Combined with the window-keyed path and the `ORDER BY last_updated_at, req_id`, re-running a window overwrites the same objects with the same bytes rather than adding duplicates.

```sql
-- Replay one window. The start is the last argument, so both bounds are named.
SELECT export.*
FROM archive.requests_s3_config c
CROSS JOIN LATERAL archive.export_requests_to_s3(
    c.s3_bucket,
    c.s3_region,
    c.s3_prefix,
    c.kms_key_id,
    '2026-11-08 06:00:00'::timestamp,   -- p_watermark_end
    '2026-11-01 06:00:00'::timestamp    -- p_watermark_start
) AS export
WHERE c.config_id = true;
```

A named window **does not move the watermark**. The window may be a historical one, and moving the watermark backwards would re-archive everything after it while moving it forwards would skip rows that were never exported. Replaying a window is inert. Leave `p_watermark_start` out and the run is the ordinary incremental one, which does advance the watermark on success.

Two caveats worth knowing:

- Each re-run adds a row to `archive.requests_s3_run_files` with the same `s3_key`. That is the audit trail, not a duplicate file — the S3 object was overwritten in place.
- Exports split at about 6 GB per file, with the overflow at `<key>_part2`, `_part3`. The export overwrites same-named objects but deletes nothing, and the IAM role has no `s3:DeleteObject` by design, so if a re-run's data shrank across a part boundary a stale `_partN` from the earlier run stays behind. That only happens if source rows were deleted, which is the thing this backup exists to survive.

## The backup bucket

Criterion 6 is "writes to the backup bucket only", enforced in two places:

- `archive.export_requests_to_s3` reads `archive.requests_s3_config` and raises unless the bucket argument equals the configured one. The configured bucket is the backup bucket, so no call reaches a different bucket. An unconfigured table is an error, not a default.
- `iam_policy_requests_s3_archive.json` grants `s3:PutObject` on one bucket prefix, with no `s3:GetObject` and no `s3:DeleteObject`. Nothing in this pipeline can read the backup back or remove a file from it.

The bucket itself must be:

- deny-by-default, with no public access;
- **without a lifecycle expiration rule** — this is the copy of record;
- in the same AWS Region as the DB instance, which AWS requires for `aws_s3.query_export_to_s3`;
- encrypted with **SSE-KMS if bucket default encryption is enabled at all**. AWS does not support exporting into a bucket encrypted with Amazon S3 managed keys (SSE-S3), and the export fails against one. If a KMS key is used, set `kms_key_id` in `archive.requests_s3_config` and fill in the key ARN in the IAM policy.

## Acceptance criteria for #652

| Criterion | Where it is enforced |
| --- | --- |
| 1. Every request, six lookups joined with `LEFT JOIN` | `archive.requests_backup_export_query_template()` |
| 2. Both identifier and readable label per joined reference | the same template; 22 source columns then 6 labels |
| 3. User id columns as-is, `users` not joined | the same template; no reference to `public.users` |
| 4. Row count in the file matches the source count for the window | the `v_source_rows <> v_total_rows_uploaded` check, which fails the run and leaves the watermark unmoved |
| 5. Re-running a window produces the same file, not a duplicate | `archive.requests_backup_s3_key(...)`, the explicit `p_watermark_start`, and the `ORDER BY` |
| 6. Writes to the backup bucket only | the bucket guard in `archive.export_requests_to_s3` and the IAM policy |

`tests/test_requests_backup_export.py` extracts the export query out of this migration and runs it against a SQLite copy of #573's schema, so the query that is verified is the query that deploys. It is also where the fan-out, the boundary behaviour and the CSV quoting are pinned.

## Completeness

`archive.assert_requests_backup_columns_complete()` runs before the first upload of every run and raises, naming the columns, if `public.requests` has a column the export does not carry.

This is not hypothetical. `data-analytics/sql/requests.csv` was exported from this table with 21 columns while #573's schema declares 22 — `created_loc` is missing from it. Without the check, the next `ALTER TABLE ... ADD COLUMN` would be left out of every backup silently and forever.

It fails the run, which is safe precisely because a failed run leaves the watermark untouched: the next run covers the gap once someone has decided how the new column should be archived. Adding a column means adding one line to `archive.requests_backup_export_query_template()`.

## Deployment order

1. Attach an IAM role to the RDS/Aurora PostgreSQL instance with the permissions in `iam_policy_requests_s3_archive.json`.
2. Create the backup bucket to the requirements in [The backup bucket](#the-backup-bucket) above: same Region as the DB instance, no public access, no lifecycle expiration, and SSE-KMS rather than SSE-S3 if default encryption is enabled.
3. Run `001_requests_s3_archive.sql` in the Saayam application database as a role allowed to create extensions and schema objects.
4. Edit `002_schedule_pg_cron.sql` and replace:
   - `<replace-with-request-archive-bucket>` with the backup bucket
   - `<replace-with-aws-region>`
   - optional `kms_key_id`
5. Run `002_schedule_pg_cron.sql` as a role allowed to create and use `pg_cron`.

Step 4 is not optional bookkeeping. `archive.requests_s3_config` is what names the backup bucket, and since #652 the export refuses to run at all until it holds a row.

## Manual run

After configuring `archive.requests_s3_config`, run:

```sql
SELECT *
FROM archive.export_requests_to_s3_from_config();
```

Settings can still be passed directly, but the bucket must be the configured backup bucket — any other value is refused, per criterion 6. So read it from the config rather than typing it:

```sql
SELECT export.*
FROM archive.requests_s3_config c
CROSS JOIN LATERAL archive.export_requests_to_s3(
    c.s3_bucket,
    c.s3_region,
    c.s3_prefix,
    c.kms_key_id
) AS export
WHERE c.config_id = true;
```

## Verification queries

Check the latest runs:

```sql
SELECT run_id,
       status,
       watermark_start,
       watermark_end,
       source_row_count,
       uploaded_row_count,
       uploaded_file_count,
       uploaded_bytes,
       error_message,
       started_at,
       finished_at
FROM archive.requests_s3_runs
ORDER BY run_id DESC
LIMIT 20;
```

Inspect files for a successful run:

```sql
SELECT partition_date,
       s3_key,
       source_row_count,
       uploaded_row_count,
       uploaded_file_count,
       uploaded_bytes
FROM archive.requests_s3_run_files
WHERE run_id = <run_id>
ORDER BY partition_date;
```

The run is marked `success` only when `source_row_count = uploaded_row_count`. Failed runs leave the watermark unchanged, so the next run retries from the last successful watermark.

## Operational notes

- `aws_s3.query_export_to_s3` returns uploaded row, file, and byte counts; the function stores those values in the run log.
- `pg_cron` must be enabled in the DB parameter group before `CREATE EXTENSION pg_cron`.
- S3 exports are append-only across windows. Re-archived updates are expected; downstream analytics should use the latest row per request by `req_id` and `last_updated_at` when a current-state view is needed. Re-running one window is the single exception, and it overwrites that window's own objects with identical bytes — see [Re-running a window](#re-running-a-window).
- Source deletion is intentionally out of scope for this issue.
- `last_updated_at` is nullable in #573's schema. A row whose watermark column is null cannot be reached by any window, so it would never be backed up at all. A `DEFAULT` and the `set_updated_at()` trigger make that unlikely in practice; a `NOT NULL` constraint would make it impossible. Worth its own issue.
