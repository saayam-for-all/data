# Stage 2 of the requests archive

[Issue #653](https://github.com/saayam-for-all/data/issues/653) builds a stakeholder
copy from stage 1. The handler reads a CSV from the backup bucket, scans its free
text and writes a new gzip CSV to a separate bucket. It never connects to Aurora
or loads user records.

## Column policy

[config.json](config.json) classifies all 28 input columns. Column order may vary.
Missing, duplicate or unexpected columns stop publication. Review the policy and
this table together when the export changes.

| Input | Action | Stakeholder value |
| --- | --- | --- |
| req_id | Drop | Omit the original request key to prevent direct joins |
| creator_id | Drop | Omit the creator's user ID |
| req_for_id | Keep | Request audience lookup code |
| req_for | Keep | Audience label |
| req_islead_id | Keep | Lead indicator lookup code |
| req_islead | Keep | Lead indicator label |
| req_cat_id | Keep | Category lookup code |
| req_cat_name | Keep | Category label |
| req_type_id | Keep | Type lookup code |
| req_type | Keep | Type label |
| req_priority_id | Keep | Priority lookup code |
| req_priority | Keep | Priority label |
| req_status_id | Keep | Status lookup code |
| req_status | Keep | Status label |
| req_loc | Coarsen | Center of a one-degree grid cell, or empty |
| iscalamity | Keep | Calamity flag |
| req_subj | Scrub | Subject with PII placeholders |
| req_desc | Scrub | Description with PII placeholders |
| req_doc_link | Drop | Omit document references |
| audio_req_desc | Drop | Omit audio references |
| submission_date | Reduce | Calendar date only, YYYY-MM-DD |
| serviced_date | Reduce | Calendar date only, YYYY-MM-DD |
| last_updated_at | Reduce | Calendar date only, YYYY-MM-DD |
| to_public | Keep | Visibility flag |
| beneficiary_id | Drop | Omit the beneficiary's user ID |
| lead_volunteer_id | Drop | Omit the lead volunteer's user ID |
| deletion_reason | Scrub | Reason with PII placeholders |
| created_loc | Drop | Omit the creator's location |

**Proposed location precision for maintainer review.** Stage 1 supplies WKT
`POINT(longitude latitude)`. Each coordinate falls in a one-degree interval
starting at an integer. The top boundaries of 180 and 90 use the last cell.
For example, `POINT(-74.006 40.7128)` becomes `POINT(-74.5 40.5)`. Malformed or
out-of-range locations become empty. Empty timestamps stay empty. Dates use the
calendar day as supplied, without timezone conversion.

## Text handling and limits

The local detectors, language selection and replay client are adapted from the
[maintainer's Task 5 kit](https://github.com/saayam-for-all/data/issues/653#issuecomment-7429470687).
For each nonblank field in `text`, combine the layered local rules, Comprehend
entities and patterns for internal request/user IDs, HTTP(S) and S3 links and
WKT points. The kit's `merge` and `redact` functions replace overlapping matches
with a single placeholder such as `[PHONE]`.

The default `ignore_entities` excludes Comprehend's AGE and DATE_TIME before
merging, preserving details such as weekdays. Local rules still mask explicit
dates of birth. No confidence threshold is applied. The kit selects Spanish by
common phrases and otherwise uses English. Scans can miss identifying context,
particularly in other languages, or mask useful place names. Review sample
output and precision before granting stakeholder access.

## Offline checks

From `data-engineering/` with Python 3.11 or newer, run the following command.
The standalone tests use in-memory S3 and an injected detector client.

```sh
python -m unittest discover -s tests -p test_requests_deidentify.py -v
```

To include the full replay, extract [pii_local_dev.zip](https://github.com/user-attachments/files/35898206/pii_local_dev.zip)
outside the checkout. Point `PII_KIT_DIR` at the directory containing
`sample_backup_export.csv`, `comprehend_spans.json` and both labeled test sets.

```sh
PII_KIT_DIR=/path/to/pii_local_dev python -m unittest discover -s tests -p test_requests_deidentify.py -v
```

The replay checks all 144 rows twice, compares compressed output bytes and
checks labeled substrings in both subject and description. It requires no AWS
credentials. Unrecorded nonblank text raises `NotRecorded`.

## Lambda configuration

Package the `requests_deidentify/` directory including `config.json` at the
deployment root. Set the handler to `requests_deidentify.lambda_function.lambda_handler`.
Use a Python runtime with botocore for S3 and boto3 for live Comprehend.

- Set `BACKUP_BUCKET` and `STAKEHOLDER_BUCKET` to distinct bucket names.
- The default `PII_BACKEND=replay` reads `PII_SPANS_FILE` (default
  `comprehend_spans.json`). Set `PII_BACKEND=live` for deployment.
- Send S3 ObjectCreated notifications from the backup bucket under
  `backup/requests/`. For a rerun, submit the same notification again.
- Restrict the role to `s3:GetObject` on the backup prefix, `s3:PutObject` on
  the stakeholder `requests/` prefix and `comprehend:DetectPiiEntities` for scans.
  Grant stakeholders read access only to the second bucket. Keep the backup
  inaccessible to them. The maintainer manages IAM, buckets and deployment.

An input such as
`backup/requests/ingest_date=2026-11-17/requests_20000101T000000_20261117T120000.csv.gz`
produces `requests/ingest_date=2026-11-17/requests_20000101T000000_20261117T120000.csv.gz`
in the stakeholder bucket. Plain `.csv` input is also accepted. The handler
constructs the destination key from the partition and time window and copies
no source metadata.

Each object is processed independently. Input streams through the CSV reader.
Compressed output above 8 MiB spills to temporary storage. A malformed row,
invalid timestamp, text over 20,000 characters, missing recording or failed
scan aborts the object before upload. Previously published objects remain in
place. The handler returns only file and row counts and suppresses raw error
details. Retry after resolving the failure.

A fixed column order, preserved row order and gzip header with zero modification
time give identical bytes for the same input, runtime, policy and detector
responses. Reprocessing replaces the same key. Live model updates or policy
changes can change redactions.
