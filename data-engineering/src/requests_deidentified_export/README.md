# requests_deidentified_export

Stage 2 of the requests archive ([#653](https://github.com/saayam-for-all/data/issues/653)). Reads a stage 1 export
from the backup bucket, removes personal data, and writes the result to the stakeholder bucket. It never connects to
the database.

```
backup bucket       backup/requests/ingest_date=.../requests_<from>_<to>.csv.gz
      |  S3 ObjectCreated
stakeholder bucket  deidentified/requests/ingest_date=.../requests_<from>_<to>.csv.gz
```

## Columns

`config.json` is what runs. It must list every column: if stage 1 adds, removes or renames one, the run stops until
someone decides what to do with it.

| Column | Rule | Why |
|---|---|---|
| `req_id` | drop | Matches a row back to the backup |
| `creator_id`, `beneficiary_id`, `lead_volunteer_id` | drop | User IDs |
| `req_for_id`, `req_for` | keep | Lookup value |
| `req_islead_id`, `req_islead` | keep | Lookup value |
| `req_cat_id`, `req_cat_name` | keep | Lookup value |
| `req_type_id`, `req_type` | keep | Lookup value |
| `req_priority_id`, `req_priority` | keep | Lookup value |
| `req_status_id`, `req_status` | keep | Lookup value |
| `iscalamity`, `to_public` | keep | Flags |
| `req_subj`, `req_desc`, `deletion_reason` | scrub | Free text. Detected PII becomes `[NAME]`, `[PHONE]` and so on |
| `req_loc` | location | Rounded to `location_decimals` places. The default, 1, is about 11 km |
| `created_loc` | drop | Where the creator was, not where help is needed |
| `submission_date`, `serviced_date`, `last_updated_at` | date | Date only. An exact time can match a row to the backup |
| `req_doc_link`, `audio_req_desc` | drop | Point to, or describe, files that are not scrubbed |

## Free text

Three sources are combined, then masked with `merge()` and `redact()` from `detectors.py`:

1. `detect_layered()` from the Task 5 detectors.
2. Amazon Comprehend, without the types in `ignored_entity_types` (`DATE_TIME` and `AGE`).
3. Extra rules in `deidentify.py` for dates of birth, `REQ-`/`SID-` references, links and coordinates. The date of
   birth rule matters because Comprehend reports those as `DATE_TIME`, which is ignored.

`detectors.py`, `comprehend_pii.py` and `replay_comprehend.py` come from the Task 5 work (#725) and the kit on #653.
The only change is in `detectors.py`: "call me back on ..." no longer masks "back" as a name.

Measured on the two labelled sets in #725, with the same 80% overlap rule:

| Test set | PII found | Clean texts changed |
|---|---|---|
| #715 author's (84 texts) | 64 of 64 | 3 of 28 |
| Independent (60 texts) | 41 of 41 | 2 of 20 |

Four of the five changed texts are place names such as "Maricopa County", which Comprehend reports as `ADDRESS`. The
fifth is a request ID, masked on purpose. Adding `ADDRESS` to the ignored types keeps the place names but misses two
street addresses.

These sets are small and invented, so check a sample of live output before giving stakeholders access. Comprehend
supports only English and Spanish; other languages rely mostly on the local rules.

## When something goes wrong

Nothing is written unless the whole file passes. A failed Comprehend call, an unknown column or an unreadable location
or date stops that file. Errors give the row, column and error type, never the text.

## Running it

| Variable | Value |
|---|---|
| `BACKUP_BUCKET` | Bucket stage 1 writes to |
| `STAKEHOLDER_BUCKET` | Must be a different bucket |
| `PII_BACKEND` | `live` when deployed. The default, `replay`, uses recorded responses |
| `PII_SPANS_FILE` | Recording for `replay` |

- **Handler:** `lambda_function.lambda_handler`
- **Permissions:** `s3:GetObject` on `backup/requests/*`, `s3:PutObject` on `deidentified/requests/*` in the stakeholder
  bucket, and `comprehend:DetectPiiEntities`
- **Regenerate a file:** invoke with `{"key": "backup/requests/..."}`. It overwrites the same output object. The bytes
  are identical for the same input, config and Comprehend responses.

Tests need no AWS access. From `data-engineering/`:

```
python -m pytest tests/test_requests_deidentified_export.py
```
