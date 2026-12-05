import csv
import gzip
import io
import json
import os
from contextlib import closing
from functools import cache
from hashlib import sha256
from pathlib import Path
from urllib.parse import unquote_plus

if __package__:
    from .privacy import broad_location, mask_text
    from .replay_comprehend import aws_client, build as build_comprehend
else:
    from privacy import broad_location, mask_text
    from replay_comprehend import aws_client, build as build_comprehend


KEEP = (
    "req_cat_id", "req_cat_name", "req_for_id", "req_for", "req_islead_id",
    "req_islead", "req_type_id", "req_type", "req_priority_id", "req_priority",
    "req_status_id", "req_status", "iscalamity", "to_public",
)
FREE_TEXT_FIELDS = {"req_subj", "req_desc"}
DATES = ("submission_date", "serviced_date", "last_updated_at")
DROP = (
    "req_id", "creator_id", "beneficiary_id", "lead_volunteer_id", "created_loc",
    "req_doc_link", "audio_req_desc", "deletion_reason",
)
INPUT_COLUMNS = {*KEEP, *FREE_TEXT_FIELDS, "req_loc", *DATES, *DROP}
CONFIG = json.loads(Path(__file__).with_name("config.json").read_text(encoding="utf-8"))
BACKUP_PREFIX = "backup/requests/"
RULES_VERSION = "v1"


def deidentify(archive, compressed, comprehend, places, *, config=None):
    """Apply the stakeholder rules to one Task 8 backup file."""
    config = CONFIG if config is None else config
    text_columns = config["text_columns"]
    if len(text_columns) != len(set(text_columns)) or not FREE_TEXT_FIELDS.issuperset(text_columns):
        raise ValueError("Invalid free-text columns in archive config")
    ignored_types = frozenset(config["ignored_entity_types"])
    data = gzip.decompress(archive) if compressed else archive
    rows = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""), strict=True)
    header = rows.fieldnames or []
    if len(header) != len(INPUT_COLUMNS) or set(header) != INPUT_COLUMNS:
        raise ValueError("Unexpected backup CSV header")

    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow((*KEEP, *text_columns, "req_loc", *DATES))

    @cache
    def location(point):
        return broad_location(point, places)

    @cache
    def redact(text, names):
        return mask_text(text, comprehend, names, ignored_types)

    for row in rows:
        if None in row or None in row.values():
            raise ValueError("Unexpected backup CSV row width")
        region, country = location(row["req_loc"])
        broad_names = frozenset(label.casefold() for label in (region, country) if label)
        writer.writerow([
            *(row[column] for column in KEEP),
            *(redact(row[column], broad_names) for column in text_columns),
            region or country,
            *(row[column][:10] for column in DATES),
        ])
    data = output.getvalue().encode("utf-8")
    return gzip.compress(data, mtime=0) if compressed else data


def process_records(records, s3, backup_bucket, stakeholder_bucket, comprehend, places):
    """Read Task 8 objects and write their transformed copies to a separate bucket."""
    from botocore.exceptions import ClientError

    if backup_bucket == stakeholder_bucket:
        raise ValueError("The backup and stakeholder buckets must be different")

    for record in records:
        source = record["s3"]
        key = unquote_plus(source["object"]["key"])
        if (source["bucket"]["name"] != backup_bucket
                or not key.startswith(BACKUP_PREFIX)
                or not key.endswith((".csv", ".csv.gz"))):
            raise ValueError("Expected a Task 8 backup CSV object")

        compressed = key.endswith(".gz")
        with closing(s3.get_object(Bucket=backup_bucket, Key=key)["Body"]) as body:
            archive = body.read()
        output = deidentify(archive, compressed, comprehend, places)
        name = key.removeprefix(BACKUP_PREFIX)
        destination = f"requests/{RULES_VERSION}/{sha256(archive).hexdigest()}/{name}"
        metadata = {"ContentEncoding": "gzip"} if compressed else {}
        try:
            s3.put_object(
                Bucket=stakeholder_bucket, Key=destination, Body=output, IfNoneMatch="*",
                ContentType="text/csv", **metadata,
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] not in {"PreconditionFailed", "412"}:
                raise


def lambda_handler(event, context):
    """Handle an S3 ObjectCreated notification for the backup prefix."""
    if event.get("Event") == "s3:TestEvent":
        return {"processed": 0}
    records = event["Records"]
    process_records(
        records, aws_client("s3"), os.environ["BACKUP_BUCKET"],
        os.environ["STAKEHOLDER_BUCKET"], build_comprehend(), aws_client("geo-places"),
    )
    return {"processed": len(records)}
