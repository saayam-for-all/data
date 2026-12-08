"""Publish de-identified request exports from S3 ObjectCreated notifications."""

import gzip
import io
import os
import re
from contextlib import ExitStack, closing
from tempfile import SpooledTemporaryFile
from urllib.parse import unquote_plus

from .replay_comprehend import build
from .transform import transform

# Only a stage 1 partition and time window may appear in an output key.
EXPORT = re.compile(
    r"backup/requests/ingest_date=(\d{4}-\d{2}-\d{2})/"
    r"requests_(\d{8}T\d{6})_(\d{8}T\d{6})\.csv(?:\.gz)?"
)


def _process_object(s3, client, source, target, key):
    """Scan a complete object before issuing a single stakeholder write."""
    match = EXPORT.fullmatch(key)
    if not match:
        raise ValueError("Expected a stage 1 request export")
    day, start, end = match.groups()
    output_key = f"requests/ingest_date={day}/requests_{start}_{end}.csv.gz"
    with SpooledTemporaryFile(max_size=8 * 1024 * 1024) as output:
        with ExitStack() as stack:
            body = stack.enter_context(closing(s3.get_object(Bucket=source, Key=key)["Body"]))
            if key.endswith(".gz"):
                body = stack.enter_context(gzip.GzipFile(fileobj=body, mode="rb"))
            reader = stack.enter_context(io.TextIOWrapper(body, encoding="utf-8-sig", newline=""))
            compressed = gzip.GzipFile(filename="", mode="wb", fileobj=output, mtime=0)
            writer = stack.enter_context(io.TextIOWrapper(compressed, encoding="utf-8", newline=""))
            count = transform(reader, writer, client)
        output.seek(0)
        s3.put_object(
            Bucket=target,
            Key=output_key,
            Body=output,
            ContentType="text/csv",
            ContentEncoding="gzip",
        )
    return count


def process_event(event, s3, client, source, target):
    """Enforce the read/write boundary independently of event-supplied values."""
    bucket = r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]"
    if not (re.fullmatch(bucket, source) and re.fullmatch(bucket, target)) or source == target:
        raise ValueError("Two distinct bucket names are required")
    records = event["Records"]
    if not records:
        raise ValueError("No S3 records")
    keys = []
    for record in records:
        obj = record["s3"]
        if (
            record["eventSource"] != "aws:s3"
            or not record["eventName"].startswith("ObjectCreated:")
            or obj["bucket"]["name"] != source
        ):
            raise ValueError("Unexpected notification source")
        keys.append(unquote_plus(obj["object"]["key"], errors="strict"))
    rows = sum(_process_object(s3, client, source, target, key) for key in keys)
    return {"files": len(keys), "rows": rows}


def lambda_handler(event, context):
    """Use runtime credentials. Never include raw text or SDK errors in Lambda logs."""
    from botocore.session import get_session

    try:
        return process_event(
            event,
            get_session().create_client("s3"),
            build(),
            os.environ["BACKUP_BUCKET"],
            os.environ["STAKEHOLDER_BUCKET"],
        )
    except Exception:  # noqa: BLE001 - sanitize failures at the Lambda boundary.
        # A failed invocation must be retried. Detector errors may contain source text.
        raise RuntimeError("Request archive de-identification failed") from None
