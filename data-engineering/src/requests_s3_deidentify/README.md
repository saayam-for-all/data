# Request archive, stage 2: de-identified copy (issue #653)

Stage 1 (`infrastructure/db/requests_s3_archive`) exports `public.requests` with its
lookup values to the backup bucket as CSV. Stage 2 reads that CSV and writes a copy with
personal data removed to a separate stakeholder bucket. It never connects to the
database, so the de-identification can be fixed and re-run from the backup at any time.

```
Aurora ──stage 1──▶ backup bucket (full copy) ──stage 2──▶ stakeholder bucket (de-identified)
```

## Files

| File | What it is |
|---|---|
| `deidentify.py` | Core logic. No AWS imports. Also runs from the command line. |
| `lambda_function.py` | S3-triggered handler. Reads the backup bucket only, writes the stakeholder bucket only. |
| `config.json` | Column groups, ignored entity types, placeholder names, location precision. |
| `detectors.py`, `comprehend_pii.py`, `replay_comprehend.py` | From `pii_local_dev.zip` on the issue, not modified. |
| `tests/test_requests_s3_deidentify.py` | 32 tests, run with no AWS account. |
| `tests/fixtures/requests_s3_deidentify/` | Sample stage 1 export, recorded Comprehend responses, labelled test cases (all synthetic). |

## Column-by-column

Every stage 1 column is in exactly one group in `config.json`. A column that is not
listed stops the batch, so a schema change can't leak a new field.

| Column | Action | Output |
|---|---|---|
| `req_id` | Kept | Needed to pick the latest row per request (stage 1 is append-only). |
| `creator_id` | Hashed | HMAC-SHA-256 hex, keyed. |
| `req_for_id`, `req_for` | Kept | SELF / OTHER lookup. |
| `req_islead_id`, `req_islead` | Kept | YES / NO lookup. |
| `req_cat_id`, `req_cat_name` | Kept | Category lookup. |
| `req_type_id`, `req_type` | Kept | Type lookup. |
| `req_priority_id`, `req_priority` | Kept | Priority lookup. |
| `req_status_id`, `req_status` | Kept | Status lookup. |
| `req_loc` | Coarsened | `POINT(lon lat)` rounded to 1 decimal (about 11 km). Unparseable values are blanked. |
| `iscalamity` | Kept | Flag. |
| `req_subj` | Scrubbed | PII replaced with placeholders such as `[PHONE]`, `[NAME]`. |
| `req_desc` | Scrubbed | Same as `req_subj`. |
| `req_doc_link` | Dropped | Can lead to uploaded documents. |
| `audio_req_desc` | Dropped | Audio of the request, too risky to scrub. |
| `submission_date` | Kept | Timestamp. |
| `serviced_date` | Kept | Timestamp. |
| `last_updated_at` | Kept | Timestamp, also the partition key. |
| `to_public` | Kept | Flag. |
| `beneficiary_id` | Hashed | Same key as `creator_id`, so one user hashes the same in every column. |
| `lead_volunteer_id` | Hashed | Same as above. |
| `deletion_reason` | Scrubbed | Free text. |
| `created_loc` | Coarsened | Same as `req_loc`. |

Hashing follows the archival design (#175): keyed HMAC-SHA-256 rather than a plain
hash, because ids have a known format and an unkeyed hash could be reversed by hashing
every candidate. The key comes from `DEID_HMAC_KEY`. Without a key the job doesn't run.

## How free text is scrubbed

For each non-blank value in `text_columns`:

1. `comprehend_pii.detect_patterns_comprehend()`: the regex patterns plus Comprehend.
2. `detectors.detect_layered()`: spoken digits ("four eight zero ..."), "name at gmail
   dot com", address rules and name cue phrases. On the 144 recorded texts this takes
   recall on the labelled cases from 103/105 to 105/105 with no new false positives.
   The two misses without it were Marathi names. Switch off with `use_layered_detectors`.
3. `merge()` and `redact()` from `detectors.py` handle the spans.

`ignored_entity_types` (default `DATE_TIME`, `AGE`) are removed before merging, so
"a ride to dialysis on Friday" stays readable and "sizes 6, 8 and 10" isn't masked as
ages. `entity_label_map` turns `SSN`, `IN_AADHAAR`, `PASSPORT_NUMBER` into `[ID]` and
`CREDIT_DEBIT_NUMBER` into `[CARD]`, matching the regex labels.

Identical texts are scanned once per file (`req_subj` often repeats `req_desc`).

## Failure behaviour

The job fails the whole file and writes nothing when:

- a Comprehend call fails. `detect_patterns_comprehend()` would fall back to regex only,
  which publishes weaker scrubbing and makes the output depend on whether a call happened
  to fail. Re-running from the backup is cheap, so the job fails instead.
- the replay client has no recording for a text (`NotRecorded`)
- the input has a column not in the config, a duplicate column, or a ragged row
- `DEID_HMAC_KEY` is missing, or the stakeholder bucket is the backup bucket
- the event names a bucket other than the backup bucket

Error messages never include the text being scanned.

## Run it locally (no AWS)

From `data-engineering/`:

```bash
python3 -m pytest tests/test_requests_s3_deidentify.py

PII_SPANS_FILE=tests/fixtures/requests_s3_deidentify/comprehend_spans.json \
DEID_HMAC_KEY=local-dev-key-not-secret \
python3 src/requests_s3_deidentify/deidentify.py \
    tests/fixtures/requests_s3_deidentify/sample_backup_export.csv /tmp/deidentified.csv
```

Running it twice gives byte-identical output.

## Deploy notes

| Env var | Value |
|---|---|
| `BACKUP_BUCKET` | Stage 1 bucket (read only) |
| `STAKEHOLDER_BUCKET` | Second bucket (write only) |
| `INPUT_PREFIX` / `OUTPUT_PREFIX` | Default `requests/`. The output keeps the stage 1 partition path. |
| `DEID_HMAC_KEY` | From Secrets Manager. Never in code, config or logs. |
| `PII_BACKEND` | `live` in AWS; `replay` (default) locally |

Permissions the role needs:

- `s3:GetObject` on `arn:aws:s3:::<backup>/requests/*`
- `s3:PutObject` on `arn:aws:s3:::<stakeholder>/requests/*`
- `comprehend:DetectPiiEntities`
- KMS decrypt/encrypt for the two buckets' keys if SSE-KMS is used

It needs no write access to the backup bucket and no database access.

Trigger: S3 `ObjectCreated` on the backup bucket, prefix `requests/`, suffix `.csv`.
To regenerate after a rule change, invoke with `{"bucket": "<backup>", "key": "<key>"}`.

boto3 is imported in two places, both in `lambda_function.py`: the Comprehend client
(through `replay_comprehend.build()`) and the S3 client for reading and writing. Both are
in the Lambda runtime already, so `requirements.txt` doesn't change.

## Open points

- `DATE_TIME` and `AGE` are ignored by default, as proposed on the issue.
- `req_id` is kept so the latest row per request can be selected. Anyone who has both
  buckets can join on it. Stakeholders should only have read access to the stakeholder bucket.
- Comprehend tags some public places as `ADDRESS` ("Tempe", "Maricopa County",
  "Mill Avenue"). That over-redacts but doesn't leak. Fixing it would need confidence
  scores, which the recording doesn't have.
- With `PII_BACKEND=live`, the output is only as repeatable as Comprehend itself. A
  service model update could change spans between runs.
