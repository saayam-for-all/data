# Requests full-fidelity backup (issue #652)

A Lambda that copies every request in a time window to the deny-by-default
backup bucket, unchanged except for the six lookup tables joined in (both
id and label kept), with `req_loc`/`created_loc` rendered as WKT text.
`public.users` is never joined; `creator_id` / `beneficiary_id` /
`lead_volunteer_id` are exported as the raw ids they already are.

This is stage one of a two-stage archive and depends on Tasks 1-4 having
been implemented and tested as part of Task 6 (issue #586, already done
separately: `data-engineering/scripts/verify_archive.py`).

## Bookkeeping

`data-engineering/infrastructure/db/requests_backup_export/001_requests_backup_export.sql`
adds:

- `archive.requests_backup_watermark` -- the last successful watermark.
- `archive.requests_backup_runs` -- one row per run (status, window,
  bucket, key, row counts).
- `archive.requests_backup_config` -- the backup bucket/region/prefix/KMS
  key. There is deliberately no parameter anywhere that lets a caller
  redirect a write to any other bucket (criterion 6: "writes go to the
  backup bucket only").

## How a run behaves

- No `watermark_start`/`watermark_end` in the event: normal scheduled mode.
  Reads the persisted watermark, exports through now, and advances the
  watermark only after a successful upload.
- Both given explicitly: a replay of that exact window. Never touches the
  persisted watermark, so it's safe to run any number of times -- the S3
  key is derived from the window itself, so a repeat call overwrites the
  same key with the same (byte-identical) content rather than producing a
  duplicate.
- Before any upload, the row count from a direct `count(*)` over the same
  window is compared against the number of rows the export query actually
  returned. A mismatch raises and nothing is uploaded or logged as
  successful.

## Known open question (confirm before deploying)

`lambda_function.py`'s own header comment explains this in detail, but in
short: the main `requests` table is referenced here as `public.requests`,
matching the already-deployed and already-verified-against-the-live-DB
`#416` archive pipeline's own SQL
(`data-engineering/infrastructure/db/requests_s3_archive/`). The six
lookup tables are referenced under `virginia_dev_saayam_rdbms`, matching
the `#573` FK-mapping audit. Nothing available in this environment could
confirm both halves came from the same live schema; another independent
`#652` submission flagged the same mismatch. Confirm both against the real
dev DB before deploying this.

## Local validation

No AWS/dev-DB access was available while building this, so it was
validated against a local Postgres reproduction with a local-disk stand-in
for S3 -- see `data-engineering/scripts/local_652_harness/` and
`data-engineering/testing/issue_652_backup_export_verification.md`.
