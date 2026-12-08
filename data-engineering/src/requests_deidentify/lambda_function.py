"""
Saayam request de-identification, stage 2 (#653).

Triggered by an S3 event on the backup bucket. For each object in the event:
read it from SOURCE_BUCKET, de-identify it with deidentify_csv, write the
result to DEST_BUCKET under the same key.

Notes:

  * Never connects to a database. Reads only SOURCE_BUCKET, writes only
    DEST_BUCKET, and refuses to run if they are the same bucket: writing back
    to the source would overwrite the backup and re-trigger this function.

  * A key ending in .gz (stage 1 writes .csv.gz by default) is decompressed
    before and recompressed after, with mtime=0 so a re-run still produces
    byte-identical output.

  * boto3 is imported inside lambda_handler only. The Comprehend client comes
    from replay_comprehend.build(); PII_BACKEND=live selects the real service.

  * Never log a row. Only keys and byte counts are logged.
"""

import gzip
import json
import os
import urllib.parse
from datetime import datetime, timezone

import deidentify
import replay_comprehend

CONFIG_FILE = os.environ.get("CONFIG_FILE", "config.json")


def log(event: str, **fields) -> None:
    """Print one JSON log line."""
    rec = {"ts": datetime.now(timezone.utc).isoformat(), "event": event}
    rec.update(fields)
    print(json.dumps(rec, default=str))


def load_config() -> dict:
    """Load config.json from next to this file."""
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, CONFIG_FILE), encoding="utf-8") as fh:
        return json.load(fh)


def get_salt() -> str:
    """Return HASH_SALT, raising if it is missing or empty."""
    salt = os.environ.get("HASH_SALT", "")
    if not salt:
        raise RuntimeError("HASH_SALT is not set or empty. Refusing to run: IDs cannot be hashed.")
    return salt


def get_buckets() -> tuple[str, str]:
    """Return (SOURCE_BUCKET, DEST_BUCKET), raising if either is unset or they are equal."""
    source = os.environ.get("SOURCE_BUCKET", "")
    dest = os.environ.get("DEST_BUCKET", "")
    if not source or not dest:
        raise RuntimeError("SOURCE_BUCKET and DEST_BUCKET must both be set.")
    if source == dest:
        raise RuntimeError(f"SOURCE_BUCKET and DEST_BUCKET are both {source!r}. Refusing to run.")
    return source, dest


def lambda_handler(event: dict, context) -> dict:
    """De-identify every object named in the S3 event and write it to DEST_BUCKET."""
    source, dest = get_buckets()
    salt = get_salt()
    config = load_config()

    import boto3                      # only the S3 read/write needs boto3
    s3 = boto3.client("s3")
    client = replay_comprehend.build()

    results = []
    for record in (event or {}).get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        if bucket != source:
            raise RuntimeError(f"event is for bucket {bucket!r}, expected SOURCE_BUCKET {source!r}.")
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])

        body = s3.get_object(Bucket=source, Key=key)["Body"].read()
        gz = key.endswith(".gz")
        if gz:
            body = gzip.decompress(body)

        out = deidentify.deidentify_csv(body.decode("utf-8"), config, client, salt).encode("utf-8")
        if gz:
            out = gzip.compress(out, mtime=0)

        s3.put_object(Bucket=dest, Key=key, Body=out)
        log("object_done", key=key, bytes_in=len(body), bytes_out=len(out))
        results.append({"key": key, "bytes": len(out)})

    return {"objects": len(results), "results": results}
