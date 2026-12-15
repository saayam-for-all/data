
# Stage 2 - PII Redaction

Related issue: https://github.com/saayam-for-all/data/issues/653

## Overview

This module reads archived request data from a CSV,
detects personal information, and replaces it with
placeholders such as [PHONE], [EMAIL], and [ADDRESS].

The original CSV is not modified.

## Configuration

The config.json file controls:
- Which text columns are scanned.
- Which PII types are ignored.

DATE_TIME and AGE are ignored by default.

## Local Testing

Use the pii_local_dev.zip package provided with
Issue #653.

Set PII_BACKEND=replay to use recorded Comprehend
responses without AWS.

Run the CSV processor:

python lambda_function.py input.csv output.csv

The replay client also needs comprehend_spans.json
available at its configured PII_SPANS_FILE path.

## S3 Processing

s3_pipeline.py reads the source CSV from S3,
redacts the configured columns, and uploads
the processed CSV to a separate bucket.

handler.py supports an S3 ObjectCreated event.
The destination bucket is configured using
REDACTED_ARCHIVE_BUCKET.

## Testing Performed

- Processed 144 synthetic CSV rows successfully.
- Verified PII replacement in all four text columns.
- Verified ignored date/time information is preserved.
- Tested S3 operations using a fake S3 client.
- Verified failures prevent incomplete uploads.
- Passed Python syntax checks.

## Deployment Notes

AWS access and deployment are handled separately.

The S3 event trigger and destination bucket must
be configured during deployment.

Structured fields such as coordinates and
beneficiary IDs are currently preserved.
Their visibility should be confirmed before
stakeholders receive access.


## CSV Column Handling

The pipeline reads the original 28-column archive CSV and
produces a redacted CSV for stakeholder access.

| Original column | Handling |
|---|---|
| req_id | Keep unchanged |
| creator_id | Remove |
| req_for_id | Keep unchanged |
| req_for | Keep unchanged |
| req_islead_id | Keep unchanged |
| req_islead | Keep unchanged |
| req_cat_id | Keep unchanged |
| req_cat_name | Keep unchanged |
| req_type_id | Keep unchanged |
| req_type | Keep unchanged |
| req_priority_id | Keep unchanged |
| req_priority | Keep unchanged |
| req_status_id | Keep unchanged |
| req_status | Keep unchanged |
| req_loc | Round coordinates to 1 decimal place |
| iscalamity | Keep unchanged |
| req_subj | Redact detected PII |
| req_desc | Redact detected PII |
| req_doc_link | Keep unchanged |
| audio_req_desc | Redact detected PII |
| submission_date | Keep unchanged |
| serviced_date | Keep unchanged |
| last_updated_at | Keep unchanged |
| to_public | Keep unchanged |
| beneficiary_id | Remove |
| lead_volunteer_id | Remove |
| deletion_reason | Redact detected PII |
| created_loc | Round coordinates to 1 decimal place |

### Configuration

The `config.json` file controls:
- Text columns scanned for PII
- Ignored entity types (`DATE_TIME` and `AGE`)
- Columns removed from the output
- Location columns generalized

### Local Validation

Tested using the provided synthetic CSV:
- 144 rows processed successfully
- Output contains 25 columns
- Three personal ID columns removed
- Location coordinates rounded to 1 decimal place
- Two runs produced byte-identical outputs

The original archive CSV is not modified.

AWS integration and deployment still require review.
