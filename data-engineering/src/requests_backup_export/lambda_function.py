"""
Saayam request archival, backup copy.

Exports the requests table to S3, incrementally, with the six lookup tables
joined in so the file reads without a lookup sheet.

This is the full fidelity copy. Nothing is hashed, masked or dropped, because
once rows are deleted from the source this file is the only one left and
anything removed here is gone for good. De-identification is a separate stage
that reads this output and writes a different bucket.

Notes:

  * The only statement issued against an application table is SELECT. The two
    tables written to, archive_watermark and archive_run_log, are the
    pipeline's own.

  * users is not joined. There is no readable label for a person that is not
    their identity, so the three user ID columns are exported as-is.

  * Every join is a LEFT JOIN. An inner join would silently drop any request
    whose reference is null or broken, and the row count would look small
    rather than wrong.

  * Source timestamps are `timestamp without time zone`. Comparing one to
    clock_timestamp() casts via the session TimeZone, so the same query returns
    different rows depending on where it runs. Connections are pinned to UTC
    and bounds are written as `now() AT TIME ZONE 'UTC'`. Keep both.

  * The window is half-open, (lo, hi], so a row on a boundary belongs to
    exactly one run. The upper bound sits lag_minutes in the past because
    last_updated_at is set when the statement runs but the row is only visible
    once the transaction commits.

  * The watermark advances only after S3 confirms the upload. A crash before
    that leaves it unmoved, the next run recomputes the same window, and the
    key is derived from the window so a repeat overwrites rather than
    duplicates.
"""

import csv
import gzip
import io
import json
import os
import time
import traceback
import uuid
import tempfile
from datetime import datetime, timezone

import boto3
from botocore.config import Config as BotoConfig
import pg8000.native

import state as state_mod

BUCKET      = os.environ["BUCKET"]
DB_PARAM    = os.environ.get("DB_PARAM", "")
STREAM      = os.environ.get("STREAM", "backup")
COMPRESS    = os.environ.get("COMPRESS", "gzip").lower()
PREFIX      = os.environ.get("S3_PREFIX", "backup")
CONFIG_FILE = os.environ.get("CONFIG_FILE", "config.json")

# The boto default is a 60s connect timeout with retries, so in a VPC with no
# route to an endpoint one unreachable service burns 80s+ before raising.
_cfg = BotoConfig(connect_timeout=10, read_timeout=60,
                  retries={"max_attempts": 3, "mode": "standard"})
s3  = boto3.client("s3", config=_cfg)
ssm = boto3.client("ssm", config=_cfg)
RUN_ID = None


def log(event, **f):
    rec = {"ts": datetime.now(timezone.utc).isoformat(), "event": event,
           "invocation": RUN_ID, "stream": STREAM}
    rec.update(f)
    print(json.dumps(rec, default=str))


def qi(n):
    return '"' + str(n).replace('"', '""') + '"'


def load_config():
    here = os.path.dirname(os.path.abspath(__file__))
    cfg = json.load(open(os.path.join(here, CONFIG_FILE)))
    seen = set()
    for j in cfg.get("joins", []):
        for k in ("column", "table", "key", "label", "as"):
            if not j.get(k):
                raise ValueError(f"join entry missing {k}: {j}")
        if j["column"] in seen:
            raise ValueError(f"duplicate join on column {j['column']}")
        seen.add(j["column"])
    if not cfg.get("timestamp_column"):
        raise ValueError("config needs timestamp_column")
    return cfg


def get_db_config():
    # DB_CONFIG_JSON is a workaround for a VPC with no route to the SSM
    # endpoint: the deploy script reads Parameter Store where it does have a
    # route and passes the value in.
    #
    # EVALUATION ONLY. A Lambda environment variable is plaintext to anyone
    # with lambda:GetFunctionConfiguration, a much wider group than can decrypt
    # a SecureString. Remove once there is an SSM interface endpoint or a NAT.
    inline = os.environ.get("DB_CONFIG_JSON")
    if inline:
        log("db_config_source", source="env", warning="evaluation only, not for production")
        d = json.loads(inline)
    else:
        d = json.loads(ssm.get_parameter(Name=DB_PARAM, WithDecryption=True)["Parameter"]["Value"])
    return {"host": d["HOST"], "user": d["USERNAME"], "password": d["PASSWORD"],
            "database": d["DATABASE NAME"], "port": int(d.get("PORT", 5432)),
            "ssl": str(d.get("SSL", "")).lower() in ("true", "require", "required", "yes", "1")}


def connect(dbc):
    conn = pg8000.native.Connection(
        user=dbc["user"], password=dbc["password"], host=dbc["host"],
        database=dbc["database"], port=dbc["port"], timeout=30,
        ssl_context=True if dbc["ssl"] else None)
    conn.run("SET TIME ZONE 'UTC'")      # see the timestamp note at the top
    return conn


def source_columns(conn, schema, table):
    rows = conn.run(
        """SELECT column_name FROM information_schema.columns
            WHERE table_schema = :s AND table_name = :t ORDER BY ordinal_position""",
        s=schema, t=table)
    if not rows:
        raise RuntimeError(f"{schema}.{table} does not exist or is not visible")
    return [r[0] for r in rows]


def build_query(cfg, columns):
    """Return (sql, out_cols). Every source column is exported, in order, with
    each join's readable value inserted directly after its ID column."""
    schema, table = cfg["schema"], cfg["table"]
    joins = cfg.get("joins", [])
    geom = set(cfg.get("geometry_columns", []))
    by_col = {j["column"]: (i, j) for i, j in enumerate(joins)}

    select, out = [], []
    for c in columns:
        if c in geom:
            # Preserve geometry type, SRID and full coordinate precision.
            # Hex-encoded EWKB supports lossless geometry restoration.
            select.append(
                f"encode(ST_AsEWKB(r.{qi(c)}, 'NDR'), 'hex') AS {qi(c)}"
            )
        else:
            select.append(f"r.{qi(c)} AS {qi(c)}")
        out.append(c)
        if c in by_col:
            i, j = by_col[c]
            select.append(f"l{i}.{qi(j['label'])} AS {qi(j['as'])}")
            out.append(j["as"])

    missing = [j["column"] for j in joins if j["column"] not in columns]
    if missing:
        raise RuntimeError(f"join columns absent from {schema}.{table}: {missing}")

    clauses = []
    for i, j in enumerate(joins):
        clauses.append(
            f"LEFT JOIN {qi(schema)}.{qi(j['table'])} l{i} "
            f"ON r.{qi(j['column'])} = l{i}.{qi(j['key'])}")

    ts, key = qi(cfg["timestamp_column"]), qi(cfg["key_column"])
    sql = (f"SELECT {', '.join(select)} "
           f"FROM {qi(schema)}.{qi(table)} r {' '.join(clauses)} "
           f"WHERE r.{ts} > :lo AND r.{ts} <= :hi "
           # req_id breaks ties so two rows with the same timestamp always come
           # out in the same order. Without it a rerun can produce a different
           # byte stream for identical data.
           f"ORDER BY r.{ts}, r.{key}")
    return sql, out


def normalize_timestamp(value):
    """Normalize a timestamp to a timezone-naive UTC datetime."""
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)

    return dt


def build_object_key(table, lo, hi):
    """Generate a deterministic S3 key from the backup window."""
    lo = normalize_timestamp(lo)
    hi = normalize_timestamp(hi)

    if hi < lo:
        raise ValueError("Backup window end precedes its start.")

    start_tag = lo.strftime("%Y%m%dT%H%M%S%f")
    end_tag = hi.strftime("%Y%m%dT%H%M%S%f")

    day = hi.strftime("%Y-%m-%d")
    ext = "csv.gz" if COMPRESS == "gzip" else "csv"

    return (
        f"{PREFIX}/{table}/ingest_date={day}/"
        f"{table}_{start_tag}_{end_tag}.{ext}"
    )

def validate_backup_destination():
    """Reject destinations outside the approved backup location."""
    expected_bucket = "saayam-virginia-archive"
    expected_prefix = "backup"

    if BUCKET != expected_bucket:
        raise RuntimeError(
            "Full-fidelity export is restricted to the backup bucket."
        )

    if PREFIX != expected_prefix:
        raise RuntimeError(
            "Full-fidelity export is restricted to the backup prefix."
        )

    if STREAM != "backup":
        raise RuntimeError(
            "Full-fidelity export requires the backup stream."
        )


def handler(event, context):
    global RUN_ID

    RUN_ID = getattr(context, "aws_request_id", None) or uuid.uuid4().hex
    event = event or {}
    triggered_by = event.get("triggered_by", "eventbridge")
    started = datetime.now(timezone.utc)

    validate_backup_destination()

    cfg = load_config()
    schema, table = cfg["schema"], cfg["table"]
    ts_col = cfg["timestamp_column"]

    conn = None
    st = None
    path = None
    lo = None
    hi = None

    def timestamp_now():
        return datetime.now(timezone.utc).replace(
            tzinfo=None
        ).isoformat(sep=" ", timespec="milliseconds")

    started_at = started.replace(
        tzinfo=None
    ).isoformat(sep=" ", timespec="milliseconds")

    log(
        "invocation_start",
        triggered_by=triggered_by,
        bucket=BUCKET,
        schema=schema,
        table=table,
        state_store=state_mod.STORE
    )

    try:
        # Reject incomplete explicit windows.
        has_from = "from" in event
        has_to = "to" in event

        if has_from != has_to:
            raise ValueError(
                "Explicit export requires both 'from' and 'to'."
            )

        explicit = has_from and has_to

        if explicit:
            lo = normalize_timestamp(event["from"])
            hi = normalize_timestamp(event["to"])

            if lo > hi:
                raise ValueError(
                    "Backup window start is ahead of its end."
                )

        conn = connect(get_db_config())

        # Count and extraction must use the same snapshot.
        conn.run("BEGIN ISOLATION LEVEL REPEATABLE READ")

        st = state_mod.build(
            conn=conn,
            s3=s3,
            bucket=BUCKET,
            invocation=RUN_ID
        )

        persist = not explicit

        if persist:
            if not st.durable:
                raise RuntimeError(
                    "Incremental export requires a durable state store."
                )

            lo = st.get_watermark(table, STREAM)
            lo = normalize_timestamp(
                lo or cfg["initial_value"]
            )

            hi = conn.run(
                "SELECT (now() AT TIME ZONE 'UTC') "
                "- make_interval(mins => :m)",
                m=int(cfg.get("lag_minutes", 5))
            )[0][0]

            hi = normalize_timestamp(hi)

        if lo > hi:
            raise RuntimeError(
                f"Backup window start {lo} is ahead of end {hi}."
            )

        columns = source_columns(conn, schema, table)
        sql, out_cols = build_query(cfg, columns)

        known = (
            {j["column"] for j in cfg["joins"]}
            | set(cfg.get("expected_unjoined", []))
            | {cfg["key_column"]}
        )

        unmapped = [
            c for c in columns
            if c.endswith("_id") and c not in known
        ]

        if unmapped:
            log(
                "unmapped_reference_columns",
                columns=unmapped,
                note="exported as raw identifiers, no readable label"
            )

        # Count records using the same transaction snapshot.
        n = conn.run(
            f"SELECT count(*) FROM {qi(schema)}.{qi(table)} r "
            f"WHERE r.{qi(ts_col)} > :lo "
            f"AND r.{qi(ts_col)} <= :hi",
            lo=lo,
            hi=hi
        )[0][0]

        if n == 0:
            if persist:
                st.touch(table, STREAM)

            st.log_run({
                "invocation": RUN_ID,
                "table": table,
                "stream": STREAM,
                "status": "nothing_to_do",
                "triggered_by": triggered_by,
                "range_from": lo,
                "range_to": hi,
                "source_rows": 0,
                "rows_written": 0,
                "bytes": 0,
                "started_at": started_at,
                "finished_at": timestamp_now()
            })

            st.flush()
            conn.run("COMMIT")

            log(
                "done",
                status="nothing_to_do",
                rows=0,
                range_from=lo,
                range_to=hi
            )

            return {
                "status": "nothing_to_do",
                "rows": 0
            }

        # Deterministic object key for the selected window.
        ext = "csv.gz" if COMPRESS == "gzip" else "csv"
        key = build_object_key(table, lo, hi)

        t0 = time.time()

        rows = conn.run(sql, lo=lo, hi=hi)

        # Secure, cross-platform temporary file.
        fd, path = tempfile.mkstemp(suffix=f".{ext}")
        os.close(fd)

        written = 0

        def write_rows(fh):
            writer = csv.writer(
                fh,
                quoting=csv.QUOTE_NOTNULL,
                lineterminator="\r\n"
            )

            writer.writerow(out_cols)

            count = 0
            for row in rows:
                writer.writerow(row)
                count += 1

            return count

        if COMPRESS == "gzip":
            with open(path, "wb") as raw:
                with gzip.GzipFile(
                    filename="",
                    mode="wb",
                    fileobj=raw,
                    mtime=0
                ) as gz:
                    with io.TextIOWrapper(
                        gz,
                        encoding="utf-8",
                        newline=""
                    ) as fh:
                        written = write_rows(fh)
        else:
            with open(
                path,
                "w",
                encoding="utf-8",
                newline=""
            ) as fh:
                written = write_rows(fh)

        size = os.path.getsize(path)

        # Never advance the watermark after a count mismatch.
        if written != n:
            raise RuntimeError(
                f"Counted {n} rows but wrote {written}. "
                "Not advancing the watermark."
            )

        # Upload must succeed before advancing the watermark.
        s3.upload_file(path, BUCKET, key)

        if persist:
            st.set_watermark(table, STREAM, hi)

        rec = {
            "invocation": RUN_ID,
            "table": table,
            "stream": STREAM,
            "status": "success",
            "triggered_by": triggered_by,
            "range_from": lo,
            "range_to": hi,
            "s3_key": key,
            "source_rows": n,
            "rows_written": written,
            "bytes": size,
            "columns_dropped": 0,
            "columns_masked": 0,
            "seconds": round(time.time() - t0, 2),
            "started_at": started_at,
            "finished_at": timestamp_now()
        }

        st.log_run(rec)
        st.flush()

        # Commit PostgreSQL bookkeeping only after successful upload.
        conn.run("COMMIT")

        log(
            "done",
            **{
                k: v for k, v in rec.items()
                if k != "invocation"
            }
        )

        return {
            "status": "success",
            "rows": written,
            "key": key,
            "columns": len(out_cols)
        }

    except Exception as exc:

        if conn is not None:
            try:
                conn.run("ROLLBACK")
            except Exception:
                pass

        log(
            "failed",
            error=str(exc),
            traceback=traceback.format_exc(limit=3)
        )

        # Record failure separately from the rolled-back transaction.
        if conn is not None and st is not None:
            try:
                conn.run("BEGIN")

                failure_state = state_mod.build(
                    conn=conn,
                    s3=s3,
                    bucket=BUCKET,
                    invocation=RUN_ID
                )

                failure_state.log_run({
                    "invocation": RUN_ID,
                    "table": table,
                    "stream": STREAM,
                    "status": "failed",
                    "triggered_by": triggered_by,
                    "range_from": lo,
                    "range_to": hi,
                    "error": str(exc),
                    "started_at": started_at,
                    "finished_at": timestamp_now()
                })

                conn.run("COMMIT")

            except Exception:
                try:
                    conn.run("ROLLBACK")
                except Exception:
                    pass

        raise

    finally:
        # Remove temporary files on success and failure.
        if path is not None:
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
            except OSError as exc:
                log("temp_cleanup_failed", error=str(exc))

        if conn is not None:
            conn.close()


lambda_handler = handler
