# requests_backup_export

Stage one of two. Copies the `requests` table to S3 incrementally, with the six
lookup tables joined in so the file reads without a lookup sheet.

This is the full fidelity copy. Nothing is hashed, masked or dropped, because
once rows are deleted from the source this file is the only one left. Stage two
reads this output and writes a de-identified copy to a different bucket.

```
Postgres  ->  backup bucket        (this)
backup    ->  stakeholder bucket   (stage two, separate Lambda)
```

**The only statement this issues against an application table is `SELECT`.**
The two tables it writes to, `archive_watermark` and `archive_run_log`, are its
own. DDL is in `sql/001_archive_bookkeeping.sql`.

## What the output looks like

Every source column is exported, in source order, with each lookup's readable
value inserted directly after its ID column. 22 source columns become 28.

```
req_id, creator_id, beneficiary_id, lead_volunteer_id,
req_cat_id, req_cat_name, req_for_id, req_for, req_islead_id, req_islead,
req_type_id, req_type, req_priority_id, req_priority, req_status_id, req_status,
req_subj, req_desc, req_doc_link, audio_req_desc, deletion_reason,
req_loc, created_loc, iscalamity, to_public,
submission_date, serviced_date, last_updated_at
```

The ID is kept, not replaced. `users` is not joined. `req_loc` and `created_loc`
go through `ST_AsText`.

## Mechanics

```
read watermark -> select the window -> upload to S3 -> advance watermark, log
```

The watermark moves last. The window is half-open `(lo, hi]`. The upper bound is
`lag_minutes` in the past. The S3 key is derived from the window so a repeat
overwrites the same object. Gzip is written with `mtime=0` so bytes are
reproducible. Writes only to the configured backup bucket.

## Local unit tests

```
cd data-engineering
python3 -m pytest tests/test_requests_backup_export.py -q
```

These tests mock S3 and the database. They do not need Aurora or AWS.

## Local Postgres harness (optional)

Needs a PostgreSQL with `tests/requests_backup_schema.sql` loaded. S3 is mocked.

```
python3 tests/requests_backup_local_test.py
```

## Deploy

Team leads deploy. This package does not create IAM, the bucket, or database
objects. Apply `sql/001_archive_bookkeeping.sql` in the application schema first.

```
STATE_STORE=postgres INLINE_DB_CREDS=1 ./scripts/deploy/deploy_requests_backup.sh
```
