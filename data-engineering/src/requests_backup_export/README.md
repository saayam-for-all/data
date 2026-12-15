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
own.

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

The ID is kept, not replaced. It is the join key back to the source, labels can
be renamed later while IDs don't change, and once the archive is the only copy
you can't recover a column you dropped.

`req_loc` and `created_loc` are exported as hex-encoded Extended
Well-Known Binary (EWKB), preserving coordinate precision, SRID,
dimensionality, empty geometries and SQL NULL values.

Restore geometry using:

    ST_GeomFromEWKB(decode(geometry_hex, 'hex'))

CSV output uses UTF-8 and csv.QUOTE_NOTNULL to distinguish SQL NULL
from empty strings while preserving Unicode, whitespace, commas,
quotes and embedded newlines.


`users` is not joined. There is no readable label for a person that isn't their
identity, and joining it would copy a name into every request that person ever
filed. The three user ID columns are exported as-is.

## Mechanics

```
read watermark -> select the window -> upload to S3 -> advance watermark, log
```

The PostgreSQL watermark advances only after a successful upload.
Source counting and extraction use a repeatable-read transaction.

Object keys are derived from both window boundaries at microsecond
precision. Explicit replay of the same window against unchanged
source data produces the same key and compressed bytes.

Incremental retries may calculate a different upper bound.
Recovery after a successful S3 upload followed by a failed database
commit requires reconciliation.

The window is half-open, `(lo, hi]`, so a row whose timestamp sits exactly on a
bound belongs to exactly one run.

The upper bound is `lag_minutes` in the past, not `now()`. `last_updated_at` is
set when the statement runs but the row is only visible once the transaction
commits, so reading up to `now()` would permanently skip a row stamped just
under the bound and committed just over it. The lag must exceed the longest
write transaction.

Every join is a `LEFT JOIN`. An inner join silently drops any request whose
reference is null or broken, and the row count looks small rather than wrong.
In dev, 218 of 221 requests have a null `lead_volunteer_id`.

## Running it locally

Needs a PostgreSQL with the schema from #573. No AWS, S3 is mocked.

```
python3 tests/requests_backup_local_test.py
```

It runs a full export, an immediate rerun that should find nothing, an
incremental run after a new row, and the same window twice to confirm the
bytes are identical.

## Deploy

```
STATE_STORE=postgres INLINE_DB_CREDS=1 ./scripts/deploy/deploy_requests_backup.sh
./scripts/deploy/deploy_requests_backup.sh invoke
./scripts/deploy/deploy_requests_backup.sh logs
```

Creates no IAM, no bucket, no database objects.

## Config
`config.json` ships inside the deployment package, keeping the lookup mappings under Git version control.

- `joins`: Adds readable lookup labels alongside the original reference IDs using LEFT JOIN.
- `geometry_columns`: Identifies geometry fields exported as hex-encoded EWKB for lossless restoration.
- `expected_unjoined`: Identifies columns intentionally exported without lookup joins, including user identifiers.
- `timestamp_column`: Defines the timestamp used to select the backup window.
- `lag_minutes`: Provides a delay before selecting the incremental window.
- `initial_value`: Defines the initial lower boundary when no watermark exists.

New unmapped reference columns are logged and exported as raw identifiers rather than silently dropped.

## Local validation - December 14, 2026

| Validation category | Passed |
|---|---:|
| Functional and transaction checks | 19 |
| Verifier helper checks | 22 |
| End-to-end verifier checks | 12 |
| Snapshot consistency checks | 3 |
| Real PostGIS geometry checks | 6 |
| Python 3.12 integration checks | 7 |
| Total | 69 |

Integration environment:
- Python 3.12.16
- PostgreSQL 16
- PostGIS 3.5.2
- Mocked AWS S3

Six synthetic requests were exported with 28 columns into a
611-byte compressed CSV. PostgreSQL COPY restored all six rows.
Both geometry columns matched the original EWKB exactly.
Same-window replay against unchanged data produced identical bytes.

## Additional limitations

- Automatic recovery after a post-upload database commit failure
  is not implemented.
- Replay against changed source data may overwrite an existing object.
- Production IAM, public access blocking, encryption and lifecycle
  configuration require independent confirmation.
- Prerequisite task completion requires team confirmation.
- Some local checks were executed as inline scripts.

## Known gaps

- Runs under `STREAM=backup`, which keeps its own watermark separate from the
  old `main` stream. The old stream's rows are left alone.
- The database password is currently passed as an environment variable because
  the VPC has no route to Parameter Store. Evaluation only.
- Scheduling is not enabled. The scheduler role does not yet trust
  `scheduler.amazonaws.com`.
- Writes to `saayam-virginia-archive` under the `backup/` prefix. The old
  pre-join exports live under `raw/` in the same bucket and are a different
  schema, so they are kept apart by prefix rather than mixed.
- The stakeholder bucket for stage two does not exist yet. It needs creating
  separately, with no path back to this one.
