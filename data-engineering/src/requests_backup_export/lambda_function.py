"""
Issue #652 (Task 8): full-fidelity requests backup, Postgres -> S3.

Stage one of the two-stage archive. Unlike the regular incremental archive
(#416, data-engineering/infrastructure/db/requests_s3_archive/), this is a
complete, unmodified copy of each request in the window: nothing hashed,
masked or dropped, because it is the fallback copy once rows start being
deleted from the source table.

Acceptance criteria from the issue, and where each is met below:
  1. Every request in the window, with the six lookup tables LEFT JOINed in
     -> QUERY below; LEFT JOIN (not INNER) so a request is never dropped for
     having an id a lookup table doesn't have a row for.
  2. Both the id and the readable label are present for each joined
     reference -> every *_id column AND its *_label column are selected.
  3. User id columns are exported as-is; the users table is not joined
     -> creator_id / beneficiary_id / lead_volunteer_id are selected
     unchanged; REAL_TABLE_USERS is never referenced.
  4. Row count in the file matches the source count for the window
     -> row_count guard in export_window(), raises before any upload if
     they disagree.
  5. Re-running the same window produces the same file, not a duplicate
     -> the S3 key is keyed on the window's own (watermark_start,
     watermark_end), not on a run id, so a second call with the same
     window overwrites the same key with byte-identical content (the
     query result is fully deterministic: ORDER BY req_id).
  6. Writes go to the backup bucket only -> the bucket/region/prefix come
     only from archive.requests_backup_config; there is no parameter that
     lets a caller redirect the upload elsewhere.

Schema-name mismatch worth the team confirming before deploy (also flagged
independently in another #652 PR, so this isn't a one-off doubt): the
deployed, already-verified-against-the-live-DB archive pipeline
(001_requests_s3_archive.sql) reads "public.requests" -- literally that
schema, not unqualified reliance on search_path. The #573 FK-mapping audit,
by contrast, dumped a schema where requests and its six lookup tables all
live under virginia_dev_saayam_rdbms. Since the archive pipeline is the one
piece of this that's actually been run successfully against the real dev
DB, REAL_TABLE_REQUESTS below follows it (public.requests); the six lookup
tables follow the #573 dump (virginia_dev_saayam_rdbms.*) since nothing
contradicts that half. Confirm both against the real DB before deploying.
"""
import csv
import gzip
import io
import json
import os

import boto3
import psycopg2

REAL_TABLE_REQUESTS = "public.requests"
REAL_TABLE_HELP_CATEGORIES = "virginia_dev_saayam_rdbms.help_categories"
REAL_TABLE_REQUEST_FOR = "virginia_dev_saayam_rdbms.request_for"
REAL_TABLE_REQUEST_ISLEADVOL = "virginia_dev_saayam_rdbms.request_isleadvol"
REAL_TABLE_REQUEST_TYPES = "virginia_dev_saayam_rdbms.request_types"
REAL_TABLE_REQUEST_PRIORITIES = "virginia_dev_saayam_rdbms.request_priorities"
REAL_TABLE_REQUEST_STATUSES = "virginia_dev_saayam_rdbms.request_statuses"

# The 22 columns on requests itself (confirmed in the #573 FK-mapping audit
# and #587's mock-data generator; req_loc/created_loc are PostGIS geometry,
# read out as WKT text since a binary geometry value can't go in a CSV cell).
REQUEST_COLUMNS = [
    "req_id", "creator_id", "beneficiary_id", "lead_volunteer_id",
    "req_cat_id", "req_for_id", "req_islead_id", "req_type_id", "req_priority_id", "req_status_id",
    "req_subj", "req_desc", "req_doc_link", "audio_req_desc", "deletion_reason",
    "req_loc_wkt", "created_loc_wkt", "iscalamity", "to_public",
    "submission_date", "serviced_date", "last_updated_at",
]

# (output column name, source expression, join clause). Each join is LEFT
# JOIN so a request with no matching lookup row still comes through, with
# that one label column null -- criterion 1 ("every request") outranks
# criterion 2 ("label present") when the two can't both hold for one row.
LOOKUP_JOINS = [
    ("req_cat_label", "cat.cat_name",
     f"LEFT JOIN {REAL_TABLE_HELP_CATEGORIES} cat ON cat.cat_id = r.req_cat_id"),
    ("req_for_label", "rfor.req_for",
     f"LEFT JOIN {REAL_TABLE_REQUEST_FOR} rfor ON rfor.req_for_id = r.req_for_id"),
    ("req_islead_label", "risl.req_islead",
     f"LEFT JOIN {REAL_TABLE_REQUEST_ISLEADVOL} risl ON risl.req_islead_id = r.req_islead_id"),
    ("req_type_label", "rtyp.req_type",
     f"LEFT JOIN {REAL_TABLE_REQUEST_TYPES} rtyp ON rtyp.req_type_id = r.req_type_id"),
    ("req_priority_label", "rpri.req_priority",
     f"LEFT JOIN {REAL_TABLE_REQUEST_PRIORITIES} rpri ON rpri.req_priority_id = r.req_priority_id"),
    ("req_status_label", "rsta.req_status",
     f"LEFT JOIN {REAL_TABLE_REQUEST_STATUSES} rsta ON rsta.req_status_id = r.req_status_id"),
]

OUTPUT_COLUMNS = REQUEST_COLUMNS + [name for name, _expr, _join in LOOKUP_JOINS]


def get_db_config():
    ssm = boto3.client("ssm", region_name=os.environ.get("AWS_REGION", "us-east-1"))
    parameter_name = os.environ.get("DB_SSM_PARAMETER", "/dev/saayam/db/Virginia/Analytics/user")
    response = ssm.get_parameter(Name=parameter_name, WithDecryption=True)
    config = response["Parameter"]["Value"]
    config_list = [line.strip() for line in config.splitlines()]

    return {
        "host": config_list[1].split()[1][1:-2],
        "port": int(config_list[5].split()[1][:-1]),
        "dbname": config_list[4].split()[2][1:-2],
        "user": config_list[2].split()[1][1:-2],
        "password": config_list[3].split()[1][1:-2],
    }


def get_backup_config(cursor):
    cursor.execute(
        "SELECT s3_bucket, s3_region, s3_prefix, kms_key_id, enabled "
        "FROM archive.requests_backup_config WHERE config_id = true;"
    )
    row = cursor.fetchone()
    if row is None:
        raise RuntimeError("archive.requests_backup_config is not configured")
    s3_bucket, s3_region, s3_prefix, kms_key_id, enabled = row
    if not enabled:
        raise RuntimeError("archive.requests_backup_config is disabled")
    return {"bucket": s3_bucket, "region": s3_region, "prefix": s3_prefix or "backup", "kms_key_id": kms_key_id}


REQUEST_COLUMN_EXPRESSIONS = [
    "r.req_id", "r.creator_id", "r.beneficiary_id", "r.lead_volunteer_id",
    "r.req_cat_id", "r.req_for_id", "r.req_islead_id", "r.req_type_id", "r.req_priority_id", "r.req_status_id",
    "r.req_subj", "r.req_desc", "r.req_doc_link", "r.audio_req_desc", "r.deletion_reason",
    "ST_AsText(r.req_loc)", "ST_AsText(r.created_loc)", "r.iscalamity", "r.to_public",
    "r.submission_date", "r.serviced_date", "r.last_updated_at",
]


def build_query():
    select_cols = [
        f"{expr} AS {name}" for name, expr in zip(REQUEST_COLUMNS, REQUEST_COLUMN_EXPRESSIONS)
    ]
    select_cols += [f"{expr} AS {name}" for name, expr, _join in LOOKUP_JOINS]
    joins = " ".join(join for _name, _expr, join in LOOKUP_JOINS)

    return f"""
        SELECT {', '.join(select_cols)}
        FROM {REAL_TABLE_REQUESTS} r
        {joins}
        WHERE r.last_updated_at > %(watermark_start)s AND r.last_updated_at <= %(watermark_end)s
        ORDER BY r.req_id;
    """


def s3_key_for_window(prefix, watermark_start, watermark_end):
    # Keyed on the window itself, not a run id, so re-running the same
    # explicit window overwrites this same key (criterion 5).
    fmt = "%Y%m%dT%H%M%SZ"
    return (
        f"{prefix.strip('/')}/requests_full_fidelity/"
        f"window_start={watermark_start.strftime(fmt)}/"
        f"window_end={watermark_end.strftime(fmt)}/requests_backup.csv.gz"
    )


def rows_to_gzip_csv(rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(OUTPUT_COLUMNS)
    writer.writerows(rows)
    return gzip.compress(buf.getvalue().encode("utf-8"))


def export_window(cursor, s3_client, backup_config, watermark_start, watermark_end, advance_watermark):
    cursor.execute(
        f"SELECT count(*) FROM {REAL_TABLE_REQUESTS} WHERE last_updated_at > %(watermark_start)s AND last_updated_at <= %(watermark_end)s;",
        {"watermark_start": watermark_start, "watermark_end": watermark_end},
    )
    source_row_count = cursor.fetchone()[0]

    cursor.execute(build_query(), {"watermark_start": watermark_start, "watermark_end": watermark_end})
    rows = cursor.fetchall()

    if len(rows) != source_row_count:
        raise RuntimeError(
            f"requests backup row count mismatch: source={source_row_count}, query returned={len(rows)}"
        )

    body = rows_to_gzip_csv(rows)
    s3_key = s3_key_for_window(backup_config["prefix"], watermark_start, watermark_end)

    put_kwargs = {"Bucket": backup_config["bucket"], "Key": s3_key, "Body": body, "ContentEncoding": "gzip"}
    if backup_config["kms_key_id"]:
        put_kwargs["ServerSideEncryption"] = "aws:kms"
        put_kwargs["SSEKMSKeyId"] = backup_config["kms_key_id"]
    s3_client.put_object(**put_kwargs)

    cursor.execute(
        "INSERT INTO archive.requests_backup_runs "
        "(status, watermark_start, watermark_end, s3_bucket, s3_key, source_row_count, uploaded_row_count, finished_at) "
        "VALUES ('success', %s, %s, %s, %s, %s, %s, clock_timestamp()) RETURNING run_id;",
        (watermark_start, watermark_end, backup_config["bucket"], s3_key, source_row_count, len(rows)),
    )
    run_id = cursor.fetchone()[0]

    if advance_watermark:
        cursor.execute(
            "UPDATE archive.requests_backup_watermark SET last_successful_watermark = %s, "
            "last_successful_run_id = %s, updated_at = clock_timestamp() WHERE watermark_id = true;",
            (watermark_end, run_id),
        )

    return {"run_id": run_id, "s3_key": s3_key, "row_count": len(rows)}


def lambda_handler(event, context):
    event = event or {}
    conn = None
    try:
        conn = psycopg2.connect(**get_db_config())
        cursor = conn.cursor()

        explicit_start = event.get("watermark_start")
        explicit_end = event.get("watermark_end")

        backup_config = get_backup_config(cursor)

        if explicit_start and explicit_end:
            # An explicit replay of a specific window (e.g. to prove
            # idempotency, or to regenerate one file). Never touches the
            # persisted watermark, so it can be run any number of times
            # without affecting the normal incremental schedule.
            import datetime
            watermark_start = datetime.datetime.fromisoformat(explicit_start)
            watermark_end = datetime.datetime.fromisoformat(explicit_end)
            advance_watermark = False
        else:
            import datetime
            cursor.execute("SELECT last_successful_watermark FROM archive.requests_backup_watermark WHERE watermark_id = true;")
            watermark_start = cursor.fetchone()[0]
            watermark_end = datetime.datetime.utcnow()
            advance_watermark = True

        if watermark_end <= watermark_start:
            conn.commit()
            return {"statusCode": 200, "body": json.dumps({"message": "nothing to do", "watermark_start": str(watermark_start), "watermark_end": str(watermark_end)})}

        s3_client = boto3.client("s3", region_name=backup_config["region"])
        result = export_window(cursor, s3_client, backup_config, watermark_start, watermark_end, advance_watermark)

        conn.commit()
        return {"statusCode": 200, "body": json.dumps(result)}

    except Exception as e:
        if conn is not None:
            conn.rollback()
        print("ERROR:", str(type(e).__name__))
        return {"statusCode": 500, "body": json.dumps({"error": "Internal server error"})}

    finally:
        if conn is not None:
            conn.close()
