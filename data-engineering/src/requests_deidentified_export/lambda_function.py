"""Stage 2 of the requests archive: backup bucket to stakeholder bucket (issue #653).

Runs on S3 ObjectCreated events from the backup bucket. To regenerate a file
after a rule change, invoke it with {"key": "backup/requests/..."}.

It never connects to the database. Logs hold object keys and row counts only.

Environment:
  BACKUP_BUCKET        bucket stage 1 writes to (read only)
  STAKEHOLDER_BUCKET   bucket stakeholders read (write only)
  PII_BACKEND          "live" for Comprehend, "replay" (default) for recorded responses
  PII_SPANS_FILE       recording used by the replay backend
"""
import gzip
import json
import os
from pathlib import Path
from urllib.parse import unquote_plus

import replay_comprehend
from deidentify import deidentify_csv

SOURCE_PREFIX = "backup/requests/"
OUTPUT_PREFIX = "deidentified/requests/"


def load_config():
    """Read the column rules shipped next to this file."""
    return json.loads(Path(__file__).with_name("config.json").read_text(encoding="utf-8"))


def create_s3_client():
    """Create the S3 client. boto3 is imported here so tests run without it."""
    import boto3
    return boto3.client("s3")


def get_buckets():
    """Return (backup, stakeholder) bucket names, refusing to use one for both."""
    backup, stakeholder = os.environ["BACKUP_BUCKET"], os.environ["STAKEHOLDER_BUCKET"]
    if not backup or not stakeholder or backup == stakeholder:
        raise ValueError("BACKUP_BUCKET and STAKEHOLDER_BUCKET must be set and different")
    return backup, stakeholder


def source_keys(event, backup_bucket):
    """Return the backup object keys named by an S3 event or a manual {"key": ...} event."""
    if "key" in event:
        keys = [event["key"]]
    else:
        keys = []
        for record in event["Records"]:
            if record["s3"]["bucket"]["name"] != backup_bucket:
                raise ValueError("event is not from BACKUP_BUCKET")
            keys.append(unquote_plus(record["s3"]["object"]["key"]))
    for key in keys:
        if not key.startswith(SOURCE_PREFIX) or not key.endswith((".csv", ".csv.gz")):
            raise ValueError(f"not a stage 1 requests export: {key}")
    return keys


def process_object(s3, comprehend, config, backup_bucket, stakeholder_bucket, key):
    """De-identify one export. The only write happens after the whole file has passed."""
    body = s3.get_object(Bucket=backup_bucket, Key=key)["Body"].read()
    compressed = key.endswith(".gz")
    text = (gzip.decompress(body) if compressed else body).decode("utf-8")

    text, rows = deidentify_csv(text, config, comprehend)

    result = text.encode("utf-8")
    if compressed:
        result = gzip.compress(result, mtime=0)     # a timestamp would change the bytes on every run
    output_key = OUTPUT_PREFIX + key[len(SOURCE_PREFIX):]
    s3.put_object(Bucket=stakeholder_bucket, Key=output_key, Body=result,
                  ContentType="application/gzip" if compressed else "text/csv")
    print(json.dumps({"event": "deidentified", "source": key, "output": output_key, "rows": rows}))
    return {"key": output_key, "rows": rows}


def lambda_handler(event, context):
    """Write a de-identified copy of every export named in the event."""
    if event.get("Event") == "s3:TestEvent":        # sent once when the notification is set up
        return {"processed": []}
    backup_bucket, stakeholder_bucket = get_buckets()
    keys = source_keys(event, backup_bucket)
    config = load_config()
    s3, comprehend = create_s3_client(), replay_comprehend.build()
    return {"processed": [
        process_object(s3, comprehend, config, backup_bucket, stakeholder_bucket, key) for key in keys
    ]}
