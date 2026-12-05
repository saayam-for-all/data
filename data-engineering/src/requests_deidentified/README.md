# Task 9: stakeholder request archive

This implements the second archive stage for [issue #653](https://github.com/saayam-for-all/data/issues/653). It reads only Task 8 backup CSV objects under `backup/requests/` and publishes a separate, de-identified object under `requests/v1/` in the stakeholder bucket. It never connects to the database. The input contract follows [Task 8 PR #701](https://github.com/saayam-for-all/data/pull/701); [PR #748](https://github.com/saayam-for-all/data/pull/748) was reviewed as a reference.

The output key includes the source file digest and privacy-rules version. A conditional S3 write preserves the first published copy on retries. A rules change requires incrementing `RULES_VERSION` and replaying the backup. Provider errors stop publication. S3 event notifications, the stakeholder bucket, its policies, and a live privacy review remain deployment work.

## Provisional column policy

The policy below is deliberately explicit and must be approved by Saayam before stakeholder release. Unknown input columns cause the job to stop so a new personal-data field cannot silently pass through.

| Backup column | Stakeholder treatment |
| --- | --- |
| `req_id` | Drop; request IDs may enable linkage to the raw backup. |
| `creator_id` | Drop user ID. |
| `beneficiary_id` | Drop user ID. |
| `lead_volunteer_id` | Drop user ID. |
| `req_cat_id` | Keep category ID. |
| `req_cat_name` | Keep category label. |
| `req_for_id` | Keep lookup ID. |
| `req_for` | Keep lookup label. |
| `req_islead_id` | Keep lookup ID. |
| `req_islead` | Keep lookup label. |
| `req_type_id` | Keep lookup ID. |
| `req_type` | Keep lookup label. |
| `req_priority_id` | Keep lookup ID. |
| `req_priority` | Keep lookup label. |
| `req_status_id` | Keep lookup ID. |
| `req_status` | Keep lookup label. |
| `req_subj` | Mask detected personal details; retain surrounding text. |
| `req_desc` | Mask detected personal details; retain surrounding text. |
| `req_doc_link` | Drop attachment link. |
| `audio_req_desc` | Drop free text or attachment reference. |
| `deletion_reason` | Drop free text. |
| `req_loc` | Replace exact WKT point with state/province, or country if unavailable. |
| `created_loc` | Drop exact creator location. |
| `iscalamity` | Keep flag. |
| `to_public` | Keep flag. |
| `submission_date` | Keep date only. |
| `serviced_date` | Keep date only. |
| `last_updated_at` | Keep date only. |

Free text uses the Task 5 detectors and typed placeholders such as `[PHONE]` and `[NAME]`, combined with Amazon Comprehend PII detection, following the measured approach in [Task 5 PR #725](https://github.com/saayam-for-all/data/pull/725). The text field list and ignored entity types are defined in `policy.json`. Text fields removed from the list are blanked. By default Comprehend age and date/time findings are ignored because they produced false positives in that evaluation. A broad state or country label can remain when Comprehend classifies it as an address. Name, contact, identifier and other address findings are masked. This still requires evaluation on approved representative text before release; synthetic tests alone cannot prove all personal details are removed.

## Validation and access

Run `python -m pytest -p no:debugging -q tests/test_requests_deidentified.py` from `data-engineering/`. The regular tests use synthetic rows with mocked services. To exercise the official [Saayam offline kit](https://github.com/saayam-for-all/data/issues/653#issuecomment-7429470687), extract it locally and set `TASK653_KIT_DIR` to that directory before running the same command. The kit supplies the 144-row backup and recorded detections. S3 and location lookups are mocked. Text missing from the recording raises an error, and confidence scores are unused.

For deployment, use `PII_BACKEND=live` (the default). A test runtime can use `PII_BACKEND=replay` with `PII_SPANS_FILE` pointing to the extracted JSON recording. Include the package directory and the packages from its `requirements.txt` in the Lambda artifact. Set the handler to `requests_deidentified.lambda_function.lambda_handler` and configure `BACKUP_BUCKET` and `STAKEHOLDER_BUCKET` environment variables.

The runtime role needs `s3:GetObject` on the backup prefix (`s3:GetObjectVersion` if source events contain version IDs), `s3:PutObject` on the stakeholder prefix, `comprehend:DetectPiiEntities`, and `geo-places:ReverseGeocode`; KMS access may also be necessary. Stakeholder consumers should have access only to the output bucket. The backup bucket and output bucket must differ. No database permissions are needed.
