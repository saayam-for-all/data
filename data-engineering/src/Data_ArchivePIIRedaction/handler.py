
import os
from urllib.parse import unquote_plus

from s3_pipeline import redact_archive_s3


def process_s3_event(event, s3_client):
    """Process newly uploaded archive CSV files."""

    destination_bucket = os.environ["REDACTED_ARCHIVE_BUCKET"]
    results = []

    for record in event.get("Records", []):
        if not record.get("eventName", "").startswith("ObjectCreated:"):
            continue

        source_bucket = record["s3"]["bucket"]["name"]
        source_key = unquote_plus(record["s3"]["object"]["key"])

        if not source_key.lower().endswith(".csv"):
            raise ValueError("Expected a CSV file")

        result = redact_archive_s3(
            s3_client=s3_client,
            source_bucket=source_bucket,
            source_key=source_key,
            destination_bucket=destination_bucket,
            destination_key=source_key,
        )

        results.append(result)

    if not results:
        raise ValueError("No S3 ObjectCreated events found")

    return {
        "status": "success",
        "processed_files": len(results),
        "results": results,
    }


def lambda_handler(event, context):
    """AWS entry point. The processing code uses an injected S3 client."""
    import boto3

    s3_client = boto3.client("s3")
    return process_s3_event(event, s3_client)
