# requests_deidentify: column by column

Stage 2 of the request backup (#653). Input: the stage 1 CSV in the backup
bucket (`requests` with 6 lookup tables joined, 28 columns). Output: the same
CSV in the stakeholder bucket, 27 columns, de-identified.

The rules live in [`config.json`](config.json), "exceptions only": a column
not listed there is kept unchanged. This file describes them; if the two ever
disagree, `config.json` is what runs.

## Where the rules come from

| Ref | Source |
|---|---|
| **S1** | hpant5's stage 1 config, `requests_archive/config.json` (#416): `creator_id`, `beneficiary_id`, `lead_volunteer_id` hashed with `sha256(value \|\| salt)`; `req_subj`, `req_desc` scrubbed. Stage 2 uses the same hash, so hashed IDs stay comparable if the same salt is used. |
| **C653** | hpant5's comment on #653: free-text columns and ignored Comprehend entity types live in config; detect with `detect_patterns_comprehend` + `replay_comprehend.build()`; mask with `merge()` / `redact()` from `detectors.py`. |
| **T9** | The Task 9 rules for #653: ignore Comprehend `DATE_TIME` and `AGE`. |
| **D175** | The #175 archival design: locations at city level, about 1 decimal place of latitude/longitude (roughly 11 km). |

## Actions

- **hash**: `sha256(value + HASH_SALT)`, lowercase hex. Empty stays empty.
  This is pseudonymisation: the same ID always gives the same hash, so rows
  still join, and a small ID space can be enumerated if the salt leaks.
- **scrub**: regex patterns plus Amazon Comprehend. Each detected span is
  replaced with `[TYPE]`, e.g. `[PHONE]`, `[NAME]`. Comprehend `DATE_TIME` and
  `AGE` entities are removed before spans are merged, so text like "Friday" or
  "5pm" stays. A date of birth is still masked by the `DOB` pattern. Blank
  values are not sent to the detector.
- **coarsen**: `POINT(lon lat)` with both numbers rounded half-up to 1 decimal
  place, e.g. `POINT(-112.0740373 33.4483771)` becomes `POINT(-112.1 33.4)`.
  Empty stays empty. Any other format fails the run rather than passing a
  precise location through.
- **drop**: the column is left out of the output file.

## All 28 columns

| # | Column | Result | Reason | Ref |
|---|---|---|---|---|
| 1 | `req_id` | kept | Request identifier, not a person. Needed to join and count. | default |
| 2 | `creator_id` | **hashed** | Identifies the user who created the request. | S1 |
| 3 | `req_for_id` | kept | Lookup code: request for self or someone else. | default |
| 4 | `req_for` | kept | Lookup label for `req_for_id`. | default |
| 5 | `req_islead_id` | kept | Lookup code: lead status. | default |
| 6 | `req_islead` | kept | Lookup label for `req_islead_id`. | default |
| 7 | `req_cat_id` | kept | Help category code. | default |
| 8 | `req_cat_name` | kept | Help category label. | default |
| 9 | `req_type_id` | kept | Request type code. | default |
| 10 | `req_type` | kept | Request type label. | default |
| 11 | `req_priority_id` | kept | Priority code. | default |
| 12 | `req_priority` | kept | Priority label. | default |
| 13 | `req_status_id` | kept | Status code. | default |
| 14 | `req_status` | kept | Status label. | default |
| 15 | `req_loc` | **coarsened** | Exact request location can point to a home. Rounded to city level. | D175 |
| 16 | `iscalamity` | kept | Flag, not personal. | default |
| 17 | `req_subj` | **scrubbed** | Free text typed by the public. Can contain names, phones, emails. | S1, C653 |
| 18 | `req_desc` | **scrubbed** | Free text typed by the public. | S1, C653 |
| 19 | `req_doc_link` | **dropped** | Our choice: links may point to personal documents; can be changed in config. | our choice |
| 20 | `audio_req_desc` | **scrubbed** | Free text, same as `req_desc`. | same as `req_desc` |
| 21 | `submission_date` | kept | Timestamp, needed for trends. | default |
| 22 | `serviced_date` | kept | Timestamp, needed for turnaround analysis. | default |
| 23 | `last_updated_at` | kept | Timestamp, stage 1 watermark column. | default |
| 24 | `to_public` | kept | Flag, not personal. | default |
| 25 | `beneficiary_id` | **hashed** | Identifies the person being helped. | S1 |
| 26 | `lead_volunteer_id` | **hashed** | Identifies the volunteer. | S1 |
| 27 | `deletion_reason` | **scrubbed** | Free text, same as `req_desc`. | same as `req_desc` |
| 28 | `created_loc` | **coarsened** | Location the request was created from. Rounded to city level. | D175 |

Totals: 18 kept, 9 transformed (3 hashed, 4 scrubbed, 2 coarsened), 1 dropped.
Output column order is the input order with `req_doc_link` removed.

"default" means the column is not listed in `config.json`, so the
exceptions-only rule keeps it unchanged.
