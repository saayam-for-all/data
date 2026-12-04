# Request archive de-identification

Task 9 reads the gzipped or plain UTF-8 CSV produced by [Task 8](https://github.com/saayam-for-all/data/pull/701). An S3 notification for `backup/requests/` triggers the Lambda. Each stakeholder object key includes the privacy rules version and source file digest. A conditional write keeps the first result on replay, including when a provider's response changes. Bump `RULES_VERSION` to publish results with revised rules.

## Column rules

| Input columns | Output |
| --- | --- |
| `req_cat_id`, `req_cat_name`, `req_for_id`, `req_for`, `req_islead_id`, `req_islead`, `req_type_id`, `req_type`, `req_priority_id`, `req_priority`, `req_status_id`, `req_status` | Keep lookup IDs and labels. |
| `iscalamity`, `to_public` | Keep. |
| `req_subj`, `req_desc` | Mask detected PII with `[REDACTED]` and retain surrounding text. |
| `req_loc` | Share the state or province, falling back to the country or a blank value. |
| `submission_date`, `serviced_date`, `last_updated_at` | Keep calendar dates at day precision. |
| `req_id`, `creator_id`, `beneficiary_id`, `lead_volunteer_id` | Drop request and user identifiers. |
| `req_doc_link`, `audio_req_desc`, `deletion_reason`, `created_loc` | Drop links, other free text and creator coordinates. |

Free text uses local patterns and Amazon Comprehend, based on the [Task 5 evaluation](https://github.com/saayam-for-all/data/pull/725). Text cues select English or Spanish. Region and country names from the coordinate lookup survive when Comprehend marks them as addresses. Provider errors stop publication of that file.

Run `python -m pytest -q tests/test_requests_deidentification.py` from `data-engineering/`. Tests use synthetic data and mock S3, Comprehend, and Amazon Location. They exercise the transform and provider failure handling. Detection quality of the managed service is outside those tests.

For deployment, install the Lambda's `requirements.txt` into the package and copy the folder's Python files to the package root. Set the handler to `lambda_function.lambda_handler` and configure `BACKUP_BUCKET` and `STAKEHOLDER_BUCKET`. The Lambda role needs `s3:GetObject` on the backup prefix, `s3:PutObject` on the stakeholder `requests/` prefix, `comprehend:DetectPiiEntities`, and `geo-places:ReverseGeocode`. Amazon Location uses `IntendedUse="Storage"` because region labels are stored. Keep stakeholder access limited to the stakeholder bucket.
