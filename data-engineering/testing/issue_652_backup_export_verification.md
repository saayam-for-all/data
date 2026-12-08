# Issue #652 — full-fidelity requests backup, Postgres -> S3

## Scope and a caveat up front

Issue #652 (Task 8 of the archive pipeline) asks for a complete,
unmodified copy of every request against the real dev DB and the real
backup bucket, with database and S3 access expected to come from the
team. That access was not available in this environment, and three other
contributors had already independently submitted work for the same issue
by the time this was written:

- PR #701 (hpant5, open) — deployed and run once against the real dev
  database on 2026-11-17.
- PR #760 (sathwik-matcha, closed, not merged)
- PR #761 (rushikeshdhumal, open) — flags the same `public.requests` vs.
  `virginia_dev_saayam_rdbms.requests` schema-name mismatch this
  submission also hit (see below).

This is a fourth, independent pass, built without copying from any of the
three above. Given no real DB/S3 access, it was validated against a local
Postgres+PostGIS reproduction of the schema with a local-disk stand-in for
S3 — the same approach used for issue #586 — rather than against the real
systems.

## What was built

- `data-engineering/src/requests_backup_export/lambda_function.py` — the
  Lambda, meant to run against the real DB/bucket once credentials exist.
- `data-engineering/infrastructure/db/requests_backup_export/001_requests_backup_export.sql`
  — bookkeeping tables (watermark, run log, bucket config), separate from
  the regular incremental archive's own bookkeeping (#416).
- `data-engineering/scripts/deploy/deploy_requests_backup_export.sh` — a
  deploy script in the same shape as this repo's other Lambda deploy
  scripts. Not run anywhere; there was no AWS access to run it against.
- `data-engineering/scripts/local_652_harness/` — the local reproduction
  this was validated against (not part of the deliverable itself).

## Results — local reproduction (41 rows: 40 ordinary + 1 deliberately broken reference)

Command: `python data-engineering/scripts/local_652_harness/run_tests.py`

| # | Check (issue's acceptance criterion) | Result | Detail |
|---|---|---|---|
| 1 | Every request exported, six lookups LEFT JOINed | PASS | 41/41 rows exported, including the row whose `req_status_id` points at a status row that doesn't exist |
| 2 | Both id and label present per joined reference | PASS | all 6 `*_id` and `*_label` column pairs present in the header; the one row with no matching status still has the id, with its label empty rather than the whole row being dropped |
| 3 | User id columns as-is, `users` never joined | PASS | header has no name/email column anywhere; `creator_id`/`beneficiary_id`/`lead_volunteer_id` are the raw ids |
| 4 | Row count matches source for the window | PASS | source `count(*)` = 41, exported rows = 41 |
| 5 | Re-running the same window is idempotent, not a duplicate | PASS | two explicit re-runs of the identical window produced the identical S3 key with identical sha256 content; neither moved the persisted watermark |
| 6 | Writes go to the backup bucket only | PASS by construction | bucket/region/prefix come only from `archive.requests_backup_config`; nothing in the event or query string can redirect a write elsewhere |

Fault injection: a wrapped cursor was used to force the row-count guard's
two numbers to disagree by exactly one (independent of the real data —
this exercises the guard itself, not just the happy path on clean data).
`export_window()` raised `requests backup row count mismatch: source=42,
query returned=41` as expected, and no S3 write or successful run-log row
followed it.

## What I'd still want the team to confirm before deploy

1. **Schema-name mismatch**, flagged in `lambda_function.py`'s own header
   comment: the deployed, already-verified `#416` archive pipeline
   (`data-engineering/infrastructure/db/requests_s3_archive/001_requests_s3_archive.sql`)
   reads `public.requests` — a literal schema qualifier, not just reliance
   on `search_path`. The `#573` FK-mapping audit, by contrast, dumped
   `requests` and all six lookup tables under `virginia_dev_saayam_rdbms`.
   This submission follows `#416`'s own working code for the main table
   (`public.requests`) and the `#573` dump for the six lookup tables
   (`virginia_dev_saayam_rdbms.*`), since nothing available here
   contradicts either half — but this is a guess at how to reconcile two
   sources that disagree, not a confirmed fact, and PR #761 independently
   flagged the same disagreement.
2. **KMS / SSE**: the Lambda supports `SSEKMSKeyId` if
   `archive.requests_backup_config.kms_key_id` is set, but this was never
   exercised against a real KMS key.
3. **Deploy script is unverified**: no AWS access was available to run it;
   review it as a draft, not as something that's been exercised end to end.
