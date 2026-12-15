
from pathlib import Path
from tempfile import TemporaryDirectory

from lambda_function import process_csv


def redact_archive_s3(
    s3_client,
    source_bucket,
    source_key,
    destination_bucket,
    destination_key,
):
    """Read an archived CSV, redact PII, and upload the cleaned CSV."""

    if not all([
        source_bucket,
        source_key,
        destination_bucket,
        destination_key,
    ]):
        raise ValueError("Bucket names and object keys are required")

    # Never overwrite the original archive.
    if (
        source_bucket == destination_bucket
    ):
        raise ValueError("Source and destination cannot be the same")

    # Read the original CSV from S3.
    response = s3_client.get_object(
        Bucket=source_bucket,
        Key=source_key,
    )
    csv_content = response["Body"].read()

    if not csv_content:
        raise ValueError("Source CSV is empty")

    # Process CSV using our existing redaction code.
    with TemporaryDirectory() as folder:
        input_path = Path(folder) / "original.csv"
        output_path = Path(folder) / "redacted.csv"

        input_path.write_bytes(csv_content)

        process_csv(input_path, output_path)

        redacted_content = output_path.read_bytes()

    # Upload only after redaction completes successfully.
    result = s3_client.put_object(
        Bucket=destination_bucket,
        Key=destination_key,
        Body=redacted_content,
        ContentType="text/csv; charset=utf-8",
    )

    return {
        "status": "success",
        "destination_bucket": destination_bucket,
        "destination_key": destination_key,
        "etag": result.get("ETag"),
    }
