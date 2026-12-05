"""S3-to-S3 request de-identification; no database connection or query."""

import csv
import gzip
import io
import json
import os
from contextlib import closing
from datetime import date, datetime
from functools import cache
from hashlib import sha256
from pathlib import Path
from urllib.parse import unquote_plus

from .privacy import broad_location, mask_text
from .replay_comprehend import ReplayComprehend


LOOKUPS = (
    "req_cat_id", "req_cat_name", "req_for_id", "req_for", "req_islead_id",
    "req_islead", "req_type_id", "req_type", "req_priority_id", "req_priority",
    "req_status_id", "req_status",
)
FLAGS = ("iscalamity", "to_public")
TEXT = ("req_subj", "req_desc")
DATES = ("submission_date", "serviced_date", "last_updated_at")
DROP = (
    "req_id", "creator_id", "beneficiary_id", "lead_volunteer_id",
    "req_doc_link", "audio_req_desc", "deletion_reason", "created_loc",
)
OUTPUT_COLUMNS = (*LOOKUPS, *FLAGS, *TEXT, "req_loc", *DATES)
INPUT_COLUMNS = set(OUTPUT_COLUMNS) | set(DROP)
BACKUP_PREFIX = "backup/requests/"
RULES_VERSION = "v1"


def load_policy():
    path = Path(__file__).with_name("policy.json")
    policy = json.loads(path.read_text(encoding="utf-8"))
    columns = frozenset(policy["text_columns"])
    ignored = frozenset(policy["ignored_entity_types"])
    if not columns <= set(TEXT) or any(not isinstance(kind, str) for kind in ignored):
        raise ValueError("Invalid text masking policy")
    return columns, ignored


def date_only(value):
    if not value:
        return ""
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        try:
            return datetime.fromisoformat(value).date().isoformat()
        except ValueError:
            raise ValueError("Invalid archive date") from None


def deidentify(raw, compressed, comprehend, places):
    """Transform exactly the 28-column Task 8 CSV; reject schema drift."""
    text_columns, ignored_types = load_policy()
    csv_bytes = gzip.decompress(raw) if compressed else raw
    reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8-sig"), newline=""), strict=True)
    header = reader.fieldnames or []
    if len(header) != len(INPUT_COLUMNS) or set(header) != INPUT_COLUMNS:
        raise ValueError("Unexpected backup CSV header")
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(OUTPUT_COLUMNS)

    @cache
    def location(point):
        return broad_location(point, places)

    @cache
    def redact(value, names):
        return mask_text(value, comprehend, names, ignored_types)

    for row in reader:
        if None in row or None in row.values():
            raise ValueError("Unexpected backup CSV row width")
        region, country = location(row["req_loc"])
        broad_names = frozenset(name for name in (region, country) if name)
        writer.writerow([
            *(row[column] for column in LOOKUPS),
            *(row[column] for column in FLAGS),
            *(redact(row[column], broad_names) if column in text_columns else "" for column in TEXT),
            region or country,
            *(date_only(row[column]) for column in DATES),
        ])
    result = output.getvalue().encode("utf-8")
    return gzip.compress(result, mtime=0) if compressed else result


def process_records(records, s3, backup_bucket, stakeholder_bucket, comprehend, places):
    """Publish once per source digest and privacy-rule version."""
    if not backup_bucket or not stakeholder_bucket or backup_bucket == stakeholder_bucket:
        raise ValueError("Distinct backup and stakeholder buckets are required")
    for record in records:
        source = record["s3"]
        key = unquote_plus(source["object"]["key"])
        if (source["bucket"]["name"] != backup_bucket
                or not key.startswith(BACKUP_PREFIX)
                or not key.endswith((".csv", ".csv.gz"))):
            raise ValueError("Expected a Task 8 backup object")
        args = {"Bucket": backup_bucket, "Key": key}
        version = source["object"].get("versionId")
        if version:
            args["VersionId"] = version
        with closing(s3.get_object(**args)["Body"]) as body:
            raw = body.read()
        compressed = key.endswith(".gz")
        result = deidentify(raw, compressed, comprehend, places)
        extension = "csv.gz" if compressed else "csv"
        destination = f"requests/{RULES_VERSION}/{sha256(raw).hexdigest()}.{extension}"
        options = {"ContentEncoding": "gzip"} if compressed else {}
        try:
            s3.put_object(Bucket=stakeholder_bucket, Key=destination, Body=result,
                          ContentType="text/csv", IfNoneMatch="*", **options)
        except Exception as exc:
            # A prior successful invocation already published this exact source.
            code = getattr(exc, "response", {}).get("Error", {}).get("Code")
            if code not in ("PreconditionFailed", "412"):
                raise


def create_clients():
    """Keep cloud client creation at the runtime boundary."""
    import boto3

    backend = os.getenv("PII_BACKEND", "live")
    if backend == "live":
        comprehend = boto3.client("comprehend")
    elif backend == "replay":
        comprehend = ReplayComprehend(os.environ["PII_SPANS_FILE"])
    else:
        raise ValueError("PII_BACKEND must be live or replay")
    return boto3.client("s3"), comprehend, boto3.client("geo-places")


def lambda_handler(event, context):
    """Process backup ObjectCreated records; no input text is logged."""
    if event.get("Event") == "s3:TestEvent":
        return {"processed": 0}
    s3, comprehend, places = create_clients()
    records = event["Records"]
    process_records(records, s3, os.environ["BACKUP_BUCKET"],
                    os.environ["STAKEHOLDER_BUCKET"], comprehend, places)
    return {"processed": len(records)}
