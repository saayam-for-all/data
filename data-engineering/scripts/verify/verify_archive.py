#!/usr/bin/env python3
"""Independent full-fidelity archive verification for Issues #586 and #652.

Requires psql, AWS CLI and the appropriate read-only credentials.
Does not modify PostgreSQL or S3.
"""

import argparse
import gzip
import json
import os
import re
import subprocess
import sys

from datetime import datetime
from pathlib import Path


SCHEMA = os.environ.get(
    "ARCHIVE_SCHEMA",
    "virginia_dev_saayam_rdbms"
)

BUCKET = os.environ.get(
    "BUCKET",
    "saayam-virginia-archive"
)

EXPECTED_BUCKET = "saayam-virginia-archive"

PASS = []
FAIL = []


def qi(value):
    """Safely quote a PostgreSQL identifier."""
    return '"' + value.replace('"', '""') + '"'


def literal(value):
    """Represent text without interpolating raw SQL literals."""
    encoded = str(value).encode("utf-8").hex()
    return f"convert_from(decode('{encoded}', 'hex'), 'UTF8')"


def qualified(schema, table):
    return f"{qi(schema)}.{qi(table)}"


def check(ok, label, detail=""):
    (PASS if ok else FAIL).append(label)

    suffix = f": {detail}" if detail else ""

    print(
        f"  [{'PASS' if ok else 'FAIL'}] "
        f"{label}{suffix}"
    )


def load_config():
    here = Path(__file__).resolve().parent

    candidates = [
        here / "../../src/requests_backup_export/config.json",
        here / "config.json"
    ]

    for path in candidates:
        if path.exists():
            with path.open(encoding="utf-8") as fh:
                return json.load(fh)

    raise RuntimeError("Cannot find config.json")


def psql_json(sql):
    """Execute a read-only query and return its JSON result."""

    env = os.environ.copy()

    env["PGCLIENTENCODING"] = "UTF8"

    env["PGOPTIONS"] = (
        env.get("PGOPTIONS", "")
        + " -c default_transaction_read_only=on"
        + " -c timezone=UTC"
        + " -c datestyle=ISO,YMD"
    ).strip()

    result = subprocess.run(
        [
            "psql",
            "-X",
            "-q",
            "-A",
            "-t",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            sql
        ],
        capture_output=True,
        env=env
    )

    if result.returncode:
        raise RuntimeError(
            "PostgreSQL verification query failed"
        )

    return json.loads(result.stdout.decode("utf-8"))


def parse_csv(text):
    """Parse CSV while preserving quoted empty strings and NULL.

    Unquoted empty field -> None
    Quoted empty field   -> ""

    Supports embedded commas, quotes, CR and LF.
    Compatible with Python 3.12.
    """

    records = []
    row = []
    pos = 0
    length = len(text)

    while pos < length:

        if text[pos] == '"':
            pos += 1
            chars = []

            while True:
                if pos >= length:
                    raise ValueError("Unterminated quoted CSV field")

                char = text[pos]
                pos += 1

                if char == '"':
                    if pos < length and text[pos] == '"':
                        chars.append('"')
                        pos += 1
                    else:
                        break
                else:
                    chars.append(char)

            value = "".join(chars)

        else:
            start = pos

            while pos < length and text[pos] not in ",\r\n":
                if text[pos] == '"':
                    raise ValueError("Unexpected CSV quote")

                pos += 1

            value = text[start:pos] or None

        row.append(value)

        if pos == length:
            records.append(row)
            break

        separator = text[pos]
        pos += 1

        if separator == ",":
            if pos == length:
                row.append(None)
                records.append(row)
            continue

        if separator == "\r":
            if pos < length and text[pos] == "\n":
                pos += 1

        elif separator != "\n":
            raise ValueError("Invalid CSV field separator")

        records.append(row)
        row = []

    return records


def normalize(value, data_type):
    """Normalize only known type-specific representations."""

    if value is None:
        return None

    if data_type == "boolean":
        mapping = {
            "t": True,
            "true": True,
            "f": False,
            "false": False
        }

        key = str(value).lower()

        if key not in mapping:
            raise ValueError("Invalid Boolean representation")

        return mapping[key]

    if data_type.startswith("timestamp"):
        return datetime.fromisoformat(str(value))

    # Text, identifiers and geometry remain exact.
    return str(value)


def source_snapshot(cfg, requested_key=None):
    """Read schema, source rows, lookups and log in one snapshot."""

    schema = cfg["schema"]
    table = cfg["table"]
    ts_col = cfg["timestamp_column"]

    source_table = qualified(schema, table)
    log_table = qualified(SCHEMA, "archive_run_log")

    key_filter = ""

    if requested_key is not None:
        key_filter = (
            f"AND s3_key = {literal(requested_key)}"
        )

    geometry = set(cfg.get("geometry_columns", []))

    source_json = "to_jsonb(r)"

    if geometry:
        pairs = []

        for column in sorted(geometry):
            pairs.extend([
                literal(column),
                f"encode(ST_AsEWKB(r.{qi(column)}, 'NDR'), 'hex')"
            ])

        source_json += (
            " || jsonb_build_object("
            + ", ".join(pairs)
            + ")"
        )

    lookup_pairs = []

    for join in cfg["joins"]:

        lookup_table = qualified(schema, join["table"])

        lookup_pairs.extend([
            literal(join["column"]),

            "(SELECT COALESCE("
            f"jsonb_object_agg({qi(join['key'])}::text, "
            f"{qi(join['label'])}::text), "
            "'{}'::jsonb) "
            f"FROM {lookup_table})"
        ])

    lookup_json = (
        "jsonb_build_object("
        + ", ".join(lookup_pairs)
        + ")"
    )

    sql = f"""
        WITH selected_run AS (
            SELECT
                s3_key,
                range_from,
                range_to,
                source_rows,
                rows_written,
                columns_dropped,
                columns_masked
            FROM {log_table}
            WHERE status = 'success'
              AND source_table = {literal(table)}
              AND stream = 'backup'
              AND s3_key IS NOT NULL
              {key_filter}
            ORDER BY run_id DESC
            LIMIT 1
        )
        SELECT jsonb_build_object(
            'run',
            (
                SELECT to_jsonb(a)
                FROM selected_run a
            ),

            'columns',
            (
                SELECT COALESCE(
                    jsonb_agg(
                        jsonb_build_object(
                            'name', column_name,
                            'type', data_type
                        )
                        ORDER BY ordinal_position
                    ),
                    '[]'::jsonb
                )
                FROM information_schema.columns
                WHERE table_schema = {literal(schema)}
                  AND table_name = {literal(table)}
            ),

            'rows',
            (
                SELECT COALESCE(
                    jsonb_agg({source_json}),
                    '[]'::jsonb
                )
                FROM {source_table} r
                CROSS JOIN selected_run a
                WHERE r.{qi(ts_col)} > a.range_from
                  AND r.{qi(ts_col)} <= a.range_to
            ),

            'lookups',
            {lookup_json}
        )
    """

    return psql_json(sql)


def download_archive(key):
    """Download only from the approved backup destination."""

    if BUCKET != EXPECTED_BUCKET:
        raise RuntimeError("Unauthorized verification bucket")

    if not key.startswith("backup/requests/"):
        raise RuntimeError("Unauthorized backup object prefix")

    result = subprocess.run(
        [
            "aws",
            "s3",
            "cp",
            f"s3://{BUCKET}/{key}",
            "-"
        ],
        capture_output=True
    )

    if result.returncode:
        raise RuntimeError("Could not download backup object")

    raw = result.stdout

    if key.endswith(".gz"):
        raw = gzip.decompress(raw)

    return raw.decode("utf-8")


def verify_records(snapshot, records, cfg):

    PASS.clear()
    FAIL.clear()

    run = snapshot["run"]
    source_rows = snapshot["rows"]
    columns = snapshot["columns"]
    lookups = snapshot["lookups"]

    joins = cfg["joins"]
    key_col = cfg["key_column"]

    source_columns = [c["name"] for c in columns]

    types = {
        c["name"]: c["type"]
        for c in columns
    }

    expected_header = []

    for column in source_columns:
        expected_header.append(column)

        for join in joins:
            if join["column"] == column:
                expected_header.append(join["as"])

    if not records:
        check(False, "Archive contains a CSV header")
        return 1

    header = records[0]
    rows = records[1:]

    valid_header = (
        bool(source_columns)
        and key_col in source_columns
        and all(j["column"] in source_columns for j in joins)
        and header == expected_header
        and len(header) == len(set(header))
    )

    check(
        valid_header,
        "Complete and correctly ordered archive header",
        f"expected={len(expected_header)} actual={len(header)}"
    )

    valid_width = all(
        len(row) == len(header)
        for row in rows
    )

    check(
        valid_width,
        "Every CSV record has the correct field count"
    )

    check(
        len(rows) == len(source_rows),
        "Row count matches source",
        f"file={len(rows)} source={len(source_rows)}"
    )

    check(
        len(rows) == run["source_rows"],
        "Row count matches logged source count"
    )

    check(
        len(rows) == run["rows_written"],
        "Row count matches logged written count"
    )

    check(
        run["columns_dropped"] == 0
        and run["columns_masked"] == 0,
        "Run log reports no dropped or masked columns"
    )

    if not valid_header or not valid_width:
        return 1

    file_by_id = {}
    duplicate_count = 0
    null_id_count = 0

    for row in rows:
        record = dict(zip(header, row))
        rid = record[key_col]

        if rid is None:
            null_id_count += 1

        if rid in file_by_id:
            duplicate_count += 1

        file_by_id[rid] = record

    source_by_id = {
        str(row[key_col]): row
        for row in source_rows
    }

    check(
        duplicate_count == 0 and null_id_count == 0,
        "No duplicate or NULL request identifiers"
    )

    missing = set(source_by_id) - set(file_by_id)
    extra = set(file_by_id) - set(source_by_id)

    check(
        not missing,
        "Every source request is present",
        f"missing={len(missing)}"
    )

    check(
        not extra,
        "Archive contains no unexpected requests",
        f"extra={len(extra)}"
    )

    bad_fields = 0
    bad_labels = 0
    fields_compared = 0
    labels_compared = 0

    for rid, source in source_by_id.items():

        if rid not in file_by_id:
            continue

        exported = file_by_id[rid]

        for column in source_columns:

            fields_compared += 1

            try:
                actual = normalize(
                    exported[column],
                    types[column]
                )

                expected = normalize(
                    source[column],
                    types[column]
                )

                if actual != expected:
                    bad_fields += 1

            except (ValueError, TypeError):
                bad_fields += 1

        for join in joins:

            labels_compared += 1

            reference = source[join["column"]]

            expected_label = (
                None
                if reference is None
                else lookups[join["column"]].get(str(reference))
            )

            if exported[join["as"]] != expected_label:
                bad_labels += 1

    check(
        bad_fields == 0 and not missing and not extra,
        "Every original source field matches",
        f"compared={fields_compared} mismatches={bad_fields}"
    )

    check(
        bad_labels == 0 and not missing and not extra,
        "Every lookup label matches",
        f"compared={labels_compared} mismatches={bad_labels}"
    )

    print(
        f"\n{len(PASS)} passed, "
        f"{len(FAIL)} failed"
    )

    return 1 if FAIL else 0


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--key",
        help="Specific S3 object key; defaults to latest backup"
    )

    args = parser.parse_args()

    try:
        if BUCKET != EXPECTED_BUCKET:
            raise RuntimeError("Unauthorized verification bucket")

        cfg = load_config()

        snapshot = source_snapshot(cfg, args.key)

        run = snapshot["run"]

        if not run:
            raise RuntimeError("No successful requests backup found")

        print(f"\nVerifying s3://{BUCKET}/{run['s3_key']}")

        print(
            f"Window: ({run['range_from']}, "
            f"{run['range_to']}]"
        )

        text = download_archive(run["s3_key"])

        records = parse_csv(text)

        return verify_records(snapshot, records, cfg)

    except (RuntimeError, ValueError, OSError, KeyError) as exc:
        print(
            f"Verification failed: {exc}",
            file=sys.stderr
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())