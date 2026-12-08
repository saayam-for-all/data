Local test harness for issue #652 (full-fidelity requests backup,
Postgres -> S3).

This folder is **not** the deliverable -- that's
`data-engineering/src/requests_backup_export/lambda_function.py` and
`data-engineering/infrastructure/db/requests_backup_export/001_requests_backup_export.sql`,
meant to run against the real dev DB and the real backup bucket once
credentials are available. This folder exists because neither was
available while doing this work, so it builds a local stand-in to prove
the Lambda meets the issue's six acceptance criteria before handing it
over.

What it does:

1. `local_schema.sql` -- `public.requests`, `public.users`, the six lookup
   tables under `virginia_dev_saayam_rdbms`, and the `archive.requests_backup_*`
   bookkeeping tables.
2. `load_mock_data.py` -- 40 ordinary requests across a two-day window,
   plus one request whose `req_status_id` points at a status row that was
   never created (inserted by temporarily dropping that one FK, then
   restoring it `NOT VALID` so every other insert stays protected).
3. `run_tests.py` -- runs `lambda_function.py` against the local DB with a
   local-disk stand-in for S3 (no real AWS access here), and checks:
   - an incremental run exports every row, including the broken-reference
     one (LEFT JOIN keeps it, with its label column empty)
   - users is never joined -- no name/email column ever appears in the
     output, only the raw `creator_id` / `beneficiary_id` / `lead_volunteer_id`
   - two explicit re-runs of the identical window overwrite the identical
     S3 key with byte-identical gzip content, and never move the
     persisted watermark
   - the row-count guard actually fires: a wrapped cursor is used to force
     a one-row mismatch between the count query and the real export
     query, and `export_window()` is confirmed to raise rather than
     silently uploading a short file

To reproduce (requires Docker and a Postgres+PostGIS image):

```
docker run -d --name saayam652 -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=saayam652 -p 55434:5432 postgis/postgis:16-3.4
psql postgresql://postgres:postgres@localhost:55434/saayam652 -f local_schema.sql
PGPASSWORD=postgres python load_mock_data.py
python run_tests.py
```

See `data-engineering/testing/issue_652_backup_export_verification.md` for
the actual results of running this.
