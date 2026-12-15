"""Functional tests against local PostgreSQL with mocked AWS services.

Geometry is stubbed locally. These tests do not establish real PostGIS
fidelity or production AWS security.
"""

import csv
import gzip
import io
import os
import sys
import tempfile
import uuid
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(
    0,
    os.path.join(HERE, "..", "src", "requests_backup_export")
)

UPLOADS = {}
UPLOAD_ATTEMPTS = []

SCHEMA = "virginia_dev_saayam_rdbms"
BUCKET = "saayam-virginia-archive"

os.environ.update(
    BUCKET=BUCKET,
    STATE_STORE="postgres",
    COMPRESS="gzip",
    STREAM="backup",
    S3_PREFIX="backup",
    CONFIG_FILE="config.json",
    ARCHIVE_SCHEMA=SCHEMA,
    AWS_EC2_METADATA_DISABLED="true"
)


class FakeS3:
    def upload_file(self, path, bucket, key):
        assert bucket == BUCKET
        assert key.startswith("backup/requests/")

        UPLOAD_ATTEMPTS.append(path)

        with open(path, "rb") as fh:
            UPLOADS[key] = fh.read()


class FailingS3:
    def upload_file(self, path, bucket, key):
        UPLOAD_ATTEMPTS.append(path)
        raise RuntimeError("Simulated S3 upload failure")


with patch("boto3.client"):
    import lambda_function as fn


class Ctx:
    def __init__(self):
        self.aws_request_id = "local-" + uuid.uuid4().hex


def run(event=None, client=None):
    with patch.object(fn, "s3", client or FakeS3()):
        return fn.handler(
            event if event is not None else {},
            Ctx()
        )


def query(sql, **params):
    conn = fn.connect(fn.get_db_config())

    try:
        return conn.run(sql, **params)
    finally:
        conn.close()


def read_csv(key):
    from pathlib import Path

    verify_dir = str(
        Path(HERE).parent / "scripts" / "verify"
    )

    if verify_dir not in sys.path:
        sys.path.insert(0, verify_dir)

    from verify_archive import parse_csv

    raw = UPLOADS[key]

    if key.endswith(".gz"):
        raw = gzip.decompress(raw)

    return parse_csv(raw.decode("utf-8"))


def watermark():
    rows = query(
        f'SELECT last_value_at FROM "{SCHEMA}".archive_watermark '
        "WHERE source_table = 'requests' AND stream = 'backup'"
    )

    return rows[0][0] if rows else None


def expect_failure(action, message):
    try:
        action()
    except Exception as exc:
        assert message.lower() in str(exc).lower(), str(exc)
    else:
        raise AssertionError("Expected invocation to fail")


def passed(number, description):
    print(f"PASS {number}: {description}")


def main():

    # Prevent accidental execution against a non-local database.
    dbc = fn.get_db_config()

    assert dbc["host"] == "127.0.0.1"
    assert int(dbc["port"]) == 5433
    assert dbc["database"] == "saayamtest"

    cfg = fn.load_config()

    event = {
        "triggered_by": "local-test",
        "from": "2000-01-01 00:00:00",
        "to": "2026-11-01 23:00:00"
    }

    initial_watermark = watermark()

    # 1. Full explicit-window export
    first = run(event)

    assert first["status"] == "success"
    assert first["rows"] > 0

    passed(1, "Explicit-window backup succeeded")

    # 2. Verify all source columns and lookup labels
    source_columns = [
        row[0] for row in query(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = :schema AND table_name = 'requests' "
            "ORDER BY ordinal_position",
            schema=SCHEMA
        )
    ]

    records = read_csv(first["key"])
    header = records[0]
    rows = records[1:]

    expected_header = []

    for column in source_columns:
        expected_header.append(column)

        for join in cfg["joins"]:
            if join["column"] == column:
                expected_header.append(join["as"])

    assert header == expected_header
    assert len(header) == 28
    assert all(len(row) == len(header) for row in rows)

    passed(2, "All 22 source columns and 6 lookup labels retained")

    # 3. Independent source row count
    expected_count = query(
        f'SELECT count(*) FROM "{SCHEMA}".requests '
        "WHERE last_updated_at > CAST(:lo AS timestamp) "
        "AND last_updated_at <= CAST(:hi AS timestamp)",
        lo=event["from"],
        hi=event["to"]
    )[0][0]

    assert len(rows) == expected_count == first["rows"]

    passed(3, "Exported row count matches PostgreSQL")

    # 4. No duplicate request identifiers
    req_index = header.index("req_id")
    ids = [row[req_index] for row in rows]

    assert len(ids) == len(set(ids))

    passed(4, "No duplicate request identifiers")

    # 5. Verify raw user identifiers independently
    users = query(
        f'SELECT req_id, creator_id, beneficiary_id, lead_volunteer_id '
        f'FROM "{SCHEMA}".requests '
        "WHERE last_updated_at > CAST(:lo AS timestamp) "
        "AND last_updated_at <= CAST(:hi AS timestamp)",
        lo=event["from"],
        hi=event["to"]
    )

    expected_users = {
        row[0]: tuple(row[1:]) for row in users
    }

    for row in rows:
        actual = tuple(
            row[header.index(column)]
            for column in (
                "creator_id",
                "beneficiary_id",
                "lead_volunteer_id"
            )
        )

        assert actual == expected_users[row[req_index]]

    passed(5, "Original user IDs and NULL values preserved")

    # 6. Independently verify all six lookup labels
    for join in cfg["joins"]:
        lookup_rows = query(
            f'SELECT "{join["key"]}", "{join["label"]}" '
            f'FROM "{SCHEMA}"."{join["table"]}"'
        )

        lookup = {
            str(row[0]): row[1] for row in lookup_rows
        }

        id_index = header.index(join["column"])
        label_index = header.index(join["as"])

        for row in rows:
            assert row[label_index] == lookup.get(row[id_index])

    passed(6, "All six lookup labels match PostgreSQL")

    # 7. Explicit-window replay
    first_bytes = UPLOADS[first["key"]]
    second = run(event)

    assert first["key"] == second["key"]
    assert first_bytes == UPLOADS[second["key"]]

    passed(7, "Repeated window produces identical key and gzip bytes")

    # 8. Explicit exports must not advance watermark
    assert watermark() == initial_watermark

    passed(8, "Explicit exports leave watermark unchanged")

    # 9. Empty window
    upload_count = len(UPLOAD_ATTEMPTS)

    empty = run({
        "from": "1900-01-01 00:00:00",
        "to": "1900-01-02 00:00:00"
    })

    assert empty["status"] == "nothing_to_do"
    assert empty["rows"] == 0
    assert len(UPLOAD_ATTEMPTS) == upload_count

    passed(9, "Empty window produces no upload")

    # 10. Upload failure and temporary file cleanup
    expect_failure(
        lambda: run(event, FailingS3()),
        "Simulated S3 upload failure"
    )

    assert watermark() == initial_watermark
    assert not os.path.exists(UPLOAD_ATTEMPTS[-1])

    passed(10, "Upload failure propagates and temporary file is removed")

    # 11. Temporary file cleanup after successful uploads
    assert all(
        not os.path.exists(path)
        for path in UPLOAD_ATTEMPTS
    )

    passed(11, "All temporary export files removed")

    # 12. Invalid explicit windows
    expect_failure(
        lambda: run({"from": event["from"]}),
        "both"
    )

    expect_failure(
        lambda: run({
            "from": event["to"],
            "to": event["from"]
        }),
        "ahead"
    )

    passed(12, "Incomplete and reversed windows rejected")

    # 13. Unauthorized destination
    with patch.object(fn, "BUCKET", "unauthorized-bucket"):
        with patch.object(fn, "connect") as mock_connect:
            expect_failure(
                lambda: run(event),
                "restricted"
            )

            mock_connect.assert_not_called()

    passed(13, "Unauthorized destination blocked")

    print("\n" + "=" * 65)
    print("ALL 13 FUNCTIONAL CHECKS PASSED")
    print("=" * 65)

def test_transaction_safety():

    # Restrict this test to the dedicated local database.
    dbc = fn.get_db_config()

    assert dbc["host"] == "127.0.0.1"
    assert int(dbc["port"]) == 5433
    assert dbc["database"] == "saayamtest"

    # Existing synthetic records are inside this test window.
    test_start = "2026-10-20 00:00:00"

    wm_table = f'"{SCHEMA}".archive_watermark'

    def watermark_record():
        return query(
            f"SELECT last_value_at, last_run_at FROM {wm_table} "
            "WHERE source_table = 'requests' "
            "AND stream = 'backup'"
        )

    original_record = watermark_record()

    def reset_watermark(value, last_run=None):
        query(
            f"INSERT INTO {wm_table} "
            "(source_table, stream, last_value_at, last_run_at) "
            "VALUES ('requests', 'backup', "
            "CAST(:value AS timestamp), "
            "CAST(:last_run AS timestamp)) "
            "ON CONFLICT (source_table, stream) DO UPDATE SET "
            "last_value_at = EXCLUDED.last_value_at, "
            "last_run_at = EXCLUDED.last_run_at",
            value=value,
            last_run=last_run
        )

    try:
        reset_watermark(test_start)
        before = watermark()

        assert before is not None
        assert str(before) == test_start

        # 14. Incremental upload failure must not advance watermark.
        expect_failure(
            lambda: run({}, FailingS3()),
            "Simulated S3 upload failure"
        )

        assert watermark() == before
        assert not os.path.exists(UPLOAD_ATTEMPTS[-1])

        passed(14, "Incremental upload failure preserves watermark")

        # 15. Successful incremental export advances watermark.
        result = run()

        assert result["status"] == "success"
        assert result["rows"] > 0
        assert watermark() > before

        passed(15, "Successful incremental export advances watermark")

        # 16. Immediate incremental replay must find no new records.
        after_success = watermark()
        upload_count = len(UPLOAD_ATTEMPTS)

        result = run()

        assert result["status"] == "nothing_to_do"
        assert watermark() == after_success
        assert len(UPLOAD_ATTEMPTS) == upload_count

        passed(16, "Immediate incremental replay produces no duplicate upload")

        # 17. Force a count mismatch by filtering the extraction query.
        reset_watermark(test_start)

        before = watermark()
        upload_count = len(UPLOAD_ATTEMPTS)

        original_build_query = fn.build_query

        def mismatched_query(cfg, columns):
            sql, out_cols = original_build_query(cfg, columns)
            return sql + " LIMIT 1", out_cols

        with patch.object(
            fn, "build_query", side_effect=mismatched_query
        ):
            expect_failure(
                lambda: run(),
                "Not advancing the watermark"
            )

        assert watermark() == before
        assert len(UPLOAD_ATTEMPTS) == upload_count

        passed(17, "Row count mismatch blocks upload and watermark advancement")

        # 18. Verify savepoint recovery after a failed log insertion.
        conn = fn.connect(fn.get_db_config())

        try:
            conn.run("BEGIN ISOLATION LEVEL REPEATABLE READ")

            state = fn.state_mod.PostgresState(conn)

            # status is varchar(30); deliberately exceed its limit.
            state.log_run({
                "invocation": "savepoint-recovery-test",
                "table": "requests",
                "stream": "backup",
                "status": "X" * 100
            })

            # This query succeeds only if the transaction recovered.
            assert conn.run("SELECT 1")[0][0] == 1

            passed(18, "Savepoint recovers transaction after log insertion failure")

        finally:
            try:
                conn.run("ROLLBACK")
            finally:
                conn.close()

    finally:
        # Restore the complete original watermark state.
        if original_record:
            reset_watermark(
                original_record[0][0],
                original_record[0][1]
            )
        else:
            query(
                f"DELETE FROM {wm_table} "
                "WHERE source_table = 'requests' "
                "AND stream = 'backup'"
            )

    assert watermark_record() == original_record

    passed(19, "Original test watermark restored")

    print("\n" + "=" * 65)
    print("ALL 19 FUNCTIONAL CHECKS PASSED")
    print("=" * 65)

def test_archive_verifier():
    import copy
    import json
    from pathlib import Path

    sys.path.insert(
        0,
        str(
            Path(HERE).parent / "scripts" / "verify"
        )
    )

    import verify_archive as verifier

    dbc = fn.get_db_config()

    assert dbc["host"] == "127.0.0.1"
    assert int(dbc["port"]) == 5433
    assert dbc["database"] == "saayamtest"

    event = {
        "triggered_by": "verifier-test",
        "from": "2000-01-01 00:00:00",
        "to": "2026-11-01 23:00:00"
    }

    result = run(event)

    assert result["status"] == "success"

    cfg = verifier.load_config()

    # Execute the verifier's actual SQL against local PostgreSQL.
    # Only replace the psql transport, not the verification query.
    def local_psql_json(sql):
        conn = fn.connect(fn.get_db_config())

        try:
            conn.run("BEGIN READ ONLY")

            value = conn.run(sql)[0][0]

            if isinstance(value, str):
                return json.loads(value)

            return value

        finally:
            try:
                conn.run("ROLLBACK")
            finally:
                conn.close()

    with patch.object(
        verifier,
        "psql_json",
        side_effect=local_psql_json
    ):
        snapshot = verifier.source_snapshot(
            cfg,
            result["key"]
        )

    assert snapshot["run"] is not None
    assert len(snapshot["rows"]) == result["rows"]

    raw = UPLOADS[result["key"]]

    if result["key"].endswith(".gz"):
        raw = gzip.decompress(raw)

    records = verifier.parse_csv(raw.decode("utf-8"))

    header = records[0]

    def verify(candidate, source=None):
        return verifier.verify_records(
            source if source is not None else snapshot,
            candidate,
            cfg
        )

    # 1. Correct archive
    assert verify(records) == 0

    print("PASS V1: Valid backup accepted")

    # 2. Missing source column
    damaged = copy.deepcopy(records)
    index = header.index("req_desc")

    for row in damaged:
        row.pop(index)

    assert verify(damaged) == 1

    print("PASS V2: Missing source column rejected")

    # 3. Missing request
    damaged = copy.deepcopy(records)
    damaged.pop()

    assert verify(damaged) == 1

    print("PASS V3: Missing request rejected")

    # 4. Duplicate request
    damaged = copy.deepcopy(records)
    damaged.append(damaged[1].copy())

    assert verify(damaged) == 1

    print("PASS V4: Duplicate request rejected")

    # 5. Modified source text
    damaged = copy.deepcopy(records)
    index = header.index("req_desc")
    damaged[1][index] = "MODIFIED"

    assert verify(damaged) == 1

    print("PASS V5: Modified source value rejected")

    # 6. Incorrect lookup label
    damaged = copy.deepcopy(records)
    index = header.index(cfg["joins"][0]["as"])
    damaged[1][index] = "INCORRECT LABEL"

    assert verify(damaged) == 1

    print("PASS V6: Incorrect lookup label rejected")

    # 7. Modified user identifier
    damaged = copy.deepcopy(records)
    index = header.index("creator_id")
    damaged[1][index] = "MODIFIED-USER"

    assert verify(damaged) == 1

    print("PASS V7: Modified user identifier rejected")

    # 8. NULL incorrectly replaced with empty string
    damaged = copy.deepcopy(records)

    index = header.index("beneficiary_id")

    target = next(
        row for row in damaged[1:]
        if row[index] is None
    )

    target[index] = ""

    assert verify(damaged) == 1

    print("PASS V8: NULL-to-empty conversion rejected")

    # 9. Whitespace modification
    damaged = copy.deepcopy(records)
    index = header.index("req_desc")
    damaged[1][index] += " "

    assert verify(damaged) == 1

    print("PASS V9: Whitespace modification rejected")

    # 10. Malformed record width
    damaged = copy.deepcopy(records)
    damaged[1].pop()

    assert verify(damaged) == 1

    print("PASS V10: Incorrect record width rejected")

    # 11. Incorrect logged source count
    damaged_snapshot = copy.deepcopy(snapshot)
    damaged_snapshot["run"]["source_rows"] += 1

    assert verify(records, damaged_snapshot) == 1

    print("PASS V11: Incorrect logged source count rejected")

    # 12. Masked column reported in bookkeeping
    damaged_snapshot = copy.deepcopy(snapshot)
    damaged_snapshot["run"]["columns_masked"] = 1

    assert verify(records, damaged_snapshot) == 1

    print("PASS V12: Masked-column backup rejected")

    print("\n" + "=" * 65)
    print("ALL 12 END-TO-END VERIFIER CHECKS PASSED")
    print("=" * 65)

def test_snapshot_consistency():

    dbc = fn.get_db_config()

    assert dbc["host"] == "127.0.0.1"
    assert int(dbc["port"]) == 5433
    assert dbc["database"] == "saayamtest"

    table = f'"{SCHEMA}".requests'

    reader = fn.connect(dbc)
    writer = fn.connect(dbc)

    request_id = "test-652-1"
    original_value = None
    modified = False

    try:
        reader.run("BEGIN ISOLATION LEVEL REPEATABLE READ")

        original_value = reader.run(
            f"SELECT req_desc FROM {table} "
            "WHERE req_id = :rid",
            rid=request_id
        )[0][0]

        replacement = "Temporary concurrent snapshot test"

        assert original_value != replacement

        # A second connection modifies and commits the source row.
        writer.run("BEGIN")

        writer.run(
            f"UPDATE {table} "
            "SET req_desc = :value "
            "WHERE req_id = :rid",
            value=replacement,
            rid=request_id
        )

        writer.run("COMMIT")
        modified = True

        # The original transaction must retain its initial snapshot.
        snapshot_value = reader.run(
            f"SELECT req_desc FROM {table} "
            "WHERE req_id = :rid",
            rid=request_id
        )[0][0]

        assert snapshot_value == original_value

        print("PASS S1: Repeatable-read snapshot remains consistent")

        # A new query outside the original snapshot sees the update.
        latest_value = writer.run(
            f"SELECT req_desc FROM {table} "
            "WHERE req_id = :rid",
            rid=request_id
        )[0][0]

        assert latest_value == replacement

        print("PASS S2: Concurrent committed modification is visible")

    finally:
        try:
            reader.run("ROLLBACK")
        finally:
            reader.close()

        try:
            writer.run("ROLLBACK")

            if modified:
                writer.run("BEGIN")

                writer.run(
                    f"UPDATE {table} "
                    "SET req_desc = :value "
                    "WHERE req_id = :rid",
                    value=original_value,
                    rid=request_id
                )

                writer.run("COMMIT")

                restored = writer.run(
                    f"SELECT req_desc FROM {table} "
                    "WHERE req_id = :rid",
                    rid=request_id
                )[0][0]

                assert restored == original_value

                print("PASS S3: Original source value restored")

        finally:
            writer.close()

    print("ALL 3 SNAPSHOT CHECKS PASSED")

if __name__ == "__main__":
    main()
    test_transaction_safety()
    test_archive_verifier()
    test_snapshot_consistency()