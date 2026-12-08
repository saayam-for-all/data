"""Lambda entry point for stage 2 of the request archive (issue #653).

Triggered by an S3 ObjectCreated event on the backup bucket (or invoked with
{"bucket": ..., "key": ...}). For each stage 1 CSV it writes a de-identified copy
to the stakeholder bucket under the same partition path.

Environment:
    BACKUP_BUCKET       bucket stage 1 writes to; the only bucket this job reads
    STAKEHOLDER_BUCKET  bucket stakeholders read; the only bucket this job writes
    INPUT_PREFIX        default "requests/"
    OUTPUT_PREFIX       default "requests/"
    DEID_HMAC_KEY       HMAC key for id columns (from Secrets Manager, never in code)
    DEID_CONFIG_PATH    optional override for config.json
    PII_BACKEND         "replay" (default, local) or "live" (real Comprehend)

The backup bucket is never written and the output carries nothing that points back
to it: no source bucket or key in the object, its metadata or its tags.
"""
import json
import logging
import os
import urllib.parse

try:
    from . import deidentify as _deid
    from . import replay_comprehend as _rc
except ImportError:
    import deidentify as _deid
    import replay_comprehend as _rc

log = logging.getLogger()
log.setLevel(logging.INFO)

DeidentificationError = _deid.DeidentificationError


def make_comprehend_client():
    """The one place a Comprehend client is created. PII_BACKEND=live switches to boto3."""
    return _rc.build()


def _s3_client():
    import boto3  # S3 I/O only; nothing in deidentify.py imports boto3

    return boto3.client("s3")


def _objects_from_event(event):
    if "Records" in event:
        return [(r["s3"]["bucket"]["name"], urllib.parse.unquote_plus(r["s3"]["object"]["key"]))
                for r in event["Records"]]
    if "bucket" in event and "key" in event:
        return [(event["bucket"], event["key"])]
    raise DeidentificationError("event has neither S3 Records nor bucket/key")


def output_key(input_key, input_prefix, output_prefix):
    if not input_key.startswith(input_prefix):
        raise DeidentificationError(f"key is outside the input prefix {input_prefix!r}")
    return output_prefix + input_key[len(input_prefix):]


def lambda_handler(event, context, s3=None, comprehend=None):
    backup = os.environ.get("BACKUP_BUCKET", "")
    stakeholder = os.environ.get("STAKEHOLDER_BUCKET", "")
    if not backup or not stakeholder:
        raise DeidentificationError("BACKUP_BUCKET and STAKEHOLDER_BUCKET must both be set")
    if backup == stakeholder:
        raise DeidentificationError("STAKEHOLDER_BUCKET must not be the backup bucket")
    in_prefix = os.environ.get("INPUT_PREFIX", "requests/")
    out_prefix = os.environ.get("OUTPUT_PREFIX", "requests/")

    cfg = _deid.load_config(os.environ.get("DEID_CONFIG_PATH"))
    key = _deid.load_hmac_key()
    objects = _objects_from_event(event)
    for bucket, obj_key in objects:  # check everything before reading anything
        if bucket != backup:
            raise DeidentificationError(f"refusing to read from {bucket!r}; only the backup bucket is allowed")
        output_key(obj_key, in_prefix, out_prefix)

    s3 = s3 or _s3_client()
    comprehend = comprehend or make_comprehend_client()
    results = []
    for bucket, obj_key in objects:
        if not obj_key.endswith(".csv"):
            log.info("skipping non-CSV object %s", obj_key)
            continue
        body = s3.get_object(Bucket=bucket, Key=obj_key)["Body"].read().decode("utf-8")
        out_csv, stats = _deid.deidentify_csv(body, cfg, key, comprehend)
        dest = output_key(obj_key, in_prefix, out_prefix)
        s3.put_object(Bucket=stakeholder, Key=dest, Body=out_csv.encode("utf-8"),
                      ContentType="text/csv; charset=utf-8")
        log.info("de-identified %s -> s3://%s/%s %s", obj_key, stakeholder, dest, json.dumps(stats))
        results.append({"output_key": dest, **stats})
    return {"statusCode": 200, "body": json.dumps(results)}
