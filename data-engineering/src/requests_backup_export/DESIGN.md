# Requests archival: design notes

These are the decisions behind the backup export and why they were made.
The README next to it covers how to run it. Issue #652.

## Two stages, not one

```
Postgres  ->  backup bucket       full fidelity, nothing removed
backup    ->  stakeholder bucket  de-identified
```

This code is stage one. Stage two (#653) reads the output of stage one and
never touches the database.

## What gets joined, and what does not

Six lookup foreign keys are LEFT JOINed. Three user ID columns stay raw:

```
req_cat_id       -> help_categories
req_for_id       -> request_for
req_islead_id    -> request_isleadvol
req_type_id      -> request_types
req_priority_id  -> request_priorities
req_status_id    -> request_statuses

creator_id, beneficiary_id, lead_volunteer_id  -> not joined
```

The ID is kept next to the label. An inner join would silently drop null or
broken references. In an archive that becomes the only copy, that is
unrecoverable.

## Incremental mechanics

```
read watermark -> select the window -> upload to S3 -> advance watermark, log
```

Window `(lo, hi]`. Upper bound is five minutes behind `now()`. Watermark moves
only after upload. Stream = `backup`, separate from any earlier `main` stream.
Gzip uses `mtime=0`. Order by `last_updated_at`, `req_id`.
