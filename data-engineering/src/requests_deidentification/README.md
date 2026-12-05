# Request archive de-identification

Task 9 reads the gzipped or plain UTF-8 CSV produced by [Task 8](https://github.com/saayam-for-all/data/pull/701). An S3 notification for `backup/requests/` triggers the Lambda. Each stakeholder object key includes the privacy rules version and source file digest. A conditional write keeps the first result on replay, including when a provider's response changes. Bump `RULES_VERSION` to publish results with revised rules.

## Column rules

| Input columns | Output |
| --- | --- |
| `req_cat_id`, `req_cat_name`, `req_for_id`, `req_for`, `req_islead_id`, `req_islead`, `req_type_id`, `req_type`, `req_priority_id`, `req_priority`, `req_status_id`, `req_status` | Keep lookup IDs and labels. |
| `iscalamity`, `to_public` | Keep. |
| `req_subj`, `req_desc` | Mask detected PII with typed placeholders such as `[PHONE]` and `[NAME]`. Keep the surrounding text. |
| `req_loc` | Share the state or province, falling back to the country or a blank value. |
| `submission_date`, `serviced_date`, `last_updated_at` | Keep calendar dates at day precision. |
| `req_id`, `creator_id`, `beneficiary_id`, `lead_volunteer_id` | Drop request and user identifiers. |
| `req_doc_link`, `audio_req_desc`, `deletion_reason`, `created_loc` | Drop links, other free text and creator coordinates. |

`config.json` lists the free-text columns and the Comprehend entity types to ignore. `DATE_TIME` and `AGE` are ignored by default. The local detector still masks explicit dates of birth. Removing a text column from the config drops it from the output. Region and country names from the coordinate lookup survive when Comprehend marks them as addresses. A provider error or missing recording stops publication of that file.

Run `python -m pytest -q tests/test_requests_deidentification.py` from `data-engineering/`. The tests run all 144 rows from the supplied synthetic Stage 1 CSV against recorded Comprehend responses. S3 and Amazon Location are mocked. The detectors come from SUDHANSHUKADAM's Task 5 evaluation, and hpant5 provided the replay client and fixtures. [Task 5 evaluation](https://github.com/saayam-for-all/data/pull/725) · [Task 9 local development bundle](https://github.com/saayam-for-all/data/issues/653#issuecomment-7429470687)

Replay is the default. Set `PII_SPANS_FILE` to the recording path locally. For deployment, install the Lambda's `requirements.txt` and copy the Python files and `config.json` to the package root. Set the handler to `lambda_function.lambda_handler`. Set `PII_BACKEND=live`, `BACKUP_BUCKET`, and `STAKEHOLDER_BUCKET`. The Lambda role needs `s3:GetObject` on the backup prefix, `s3:PutObject` on the stakeholder `requests/` prefix, `comprehend:DetectPiiEntities`, and `geo-places:ReverseGeocode`. Confirm the Amazon Location permission with the maintainer before deployment. Keep stakeholder access limited to the stakeholder bucket.
