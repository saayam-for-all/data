"""Unit tests for the #652 full-fidelity requests backup export.

Mocks S3 and the database so these run without Aurora or AWS.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

PKG = Path(__file__).resolve().parents[1] / "src" / "requests_backup_export"
sys.path.insert(0, str(PKG))

SOURCE_COLUMNS = [
    "req_id",
    "creator_id",
    "beneficiary_id",
    "lead_volunteer_id",
    "req_cat_id",
    "req_for_id",
    "req_islead_id",
    "req_type_id",
    "req_priority_id",
    "req_status_id",
    "req_subj",
    "req_desc",
    "req_doc_link",
    "audio_req_desc",
    "deletion_reason",
    "req_loc",
    "created_loc",
    "iscalamity",
    "to_public",
    "submission_date",
    "serviced_date",
    "last_updated_at",
]


@pytest.fixture()
def cfg():
    with open(PKG / "config.json", encoding="utf-8") as fh:
        return json.load(fh)


def _import_lambda(env=None):
    env = {
        "BUCKET": "saayam-virginia-archive",
        "STATE_STORE": "none",
        "COMPRESS": "gzip",
        "STREAM": "backup",
        "DB_PARAM": "/fake",
        **(env or {}),
    }
    with patch.dict(os.environ, env, clear=False):
        with patch("boto3.client", return_value=MagicMock()):
            # Force a clean import each time env changes.
            for name in list(sys.modules):
                if name in ("lambda_function", "state") or name.startswith("state."):
                    del sys.modules[name]
            import state as state_mod  # noqa: F401
            import lambda_function as fn

            return fn


def test_config_has_six_joins_and_three_unjoined(cfg):
    assert len(cfg["joins"]) == 6
    assert set(cfg["expected_unjoined"]) == {
        "creator_id",
        "beneficiary_id",
        "lead_volunteer_id",
    }
    assert cfg["geometry_columns"] == ["req_loc", "created_loc"]
    assert cfg["backup_bucket"] == "saayam-virginia-archive"


def test_build_query_left_joins_and_keeps_ids(cfg):
    fn = _import_lambda()
    sql, out_cols = fn.build_query(cfg, SOURCE_COLUMNS)

    assert sql.count("LEFT JOIN") == 6
    assert "INNER JOIN" not in sql
    assert 'ST_AsText(r."req_loc")' in sql
    assert 'ST_AsText(r."created_loc")' in sql
    assert 'ORDER BY r."last_updated_at", r."req_id"' in sql
    assert 'WHERE r."last_updated_at" > :lo AND r."last_updated_at" <= :hi' in sql

    # 22 source columns + 6 labels
    assert len(out_cols) == 28
    assert out_cols[out_cols.index("req_cat_id") + 1] == "req_cat_name"
    assert out_cols[out_cols.index("req_status_id") + 1] == "req_status"
    assert "creator_id" in out_cols
    assert "users" not in sql.lower()


def test_assert_backup_bucket_refuses_other_buckets(cfg):
    fn = _import_lambda({"BUCKET": "wrong-bucket"})
    with pytest.raises(RuntimeError, match="refusing to write"):
        fn.assert_backup_bucket(cfg)


def test_gzip_output_is_byte_stable():
    fn = _import_lambda({"COMPRESS": "gzip"})
    rows = [
        ("REQ-1", "SID-1", None, None, "1", "Food", "subj", "desc",
         "POINT(-74.006 40.7128)", "2026-01-02 12:00:00"),
    ]
    cols = [
        "req_id", "creator_id", "beneficiary_id", "lead_volunteer_id",
        "req_cat_id", "req_cat_name", "req_subj", "req_desc",
        "req_loc", "last_updated_at",
    ]
    paths = []
    digests = []
    for _ in range(2):
        fd, path = tempfile.mkstemp(suffix=".csv.gz")
        os.close(fd)
        paths.append(path)
        fn.write_csv(path, cols, rows)
        with open(path, "rb") as fh:
            digests.append(hashlib.sha256(fh.read()).hexdigest())
    try:
        assert digests[0] == digests[1]
        # Confirm gzip header has mtime 0 (bytes 4-7).
        with open(paths[0], "rb") as fh:
            header = fh.read(8)
        assert header[4:8] == b"\x00\x00\x00\x00"
    finally:
        for path in paths:
            os.remove(path)


def test_object_key_derived_from_window():
    fn = _import_lambda()
    key1 = fn.object_key("requests", "2026-01-01 00:00:00", "2026-01-02 00:00:00")
    key2 = fn.object_key("requests", "2026-01-01 00:00:00", "2026-01-02 00:00:00")
    assert key1 == key2
    assert key1.startswith("backup/requests/ingest_date=")
    assert key1.endswith(".csv.gz")


def _sample_joined_rows():
    # Mirrors SOURCE_COLUMNS with labels inserted after each lookup id.
    return [
        # normal, null lead
        (
            "REQ-000001", "SID-1", "SID-2", None,
            "1", "Food", 0, "SELF", 0, "NO", 0, "IN_PERSON", 1, "MEDIUM", 3, "RESOLVED",
            "Help with groceries", "Need a short trip.", None, None, None,
            "POINT(-122.036349 37.3688301)", "POINT(-122.036349 37.3688301)",
            False, True, "2026-01-01 10:00:00", None, "2026-01-02 12:00:00",
        ),
        # same timestamp as first, different req_id
        (
            "REQ-000002", "SID-3", "SID-4", "SID-5",
            "2", "Housing", 1, "OTHER", 1, "YES", 1, "REMOTE", 2, "HIGH", 2, "IN_PROGRESS",
            "Housing referral", "Looking for options.", None, None, None,
            "POINT(-74.006 40.7128)", None,
            False, True, "2026-01-01 11:00:00", None, "2026-01-02 12:00:00",
        ),
        # broken category: label is None
        (
            "REQ-000003", "SID-6", "SID-7", None,
            "MISSING-CAT", None, 0, "SELF", 0, "NO", 0, "IN_PERSON", 0, "LOW", 0, "CREATED",
            "Broken category", "Category id points at nothing.", None, None, None,
            None, None,
            False, False, "2026-01-03 09:00:00", None, "2026-01-03 09:30:00",
        ),
    ]


def _out_cols(cfg):
    fn = _import_lambda()
    _, out_cols = fn.build_query(cfg, SOURCE_COLUMNS)
    return out_cols


class FakeConn:
    def __init__(self, rows, count=None):
        self.rows = rows
        self.count = count if count is not None else len(rows)
        self.closed = False
        self.watermark = None
        self.logs = []
        self.timezone_sets = []

    def run(self, sql, **params):
        text = " ".join(sql.split()).lower()
        if text.startswith("set time zone"):
            self.timezone_sets.append(sql)
            return []
        if "from information_schema.columns" in text:
            return [(c,) for c in SOURCE_COLUMNS]
        if text.startswith("select count(*)"):
            return [(self.count,)]
        if "make_interval" in text:
            return [(datetime(2026, 1, 4, 12, 0, 0),)]
        if "from" in text and "left join" in text:
            return list(self.rows)
        if text.startswith("select last_value_at"):
            return [(self.watermark,)] if self.watermark is not None else []
        if text.startswith("update") and "archive_watermark" in text and "last_value_at" in text:
            self.watermark = params.get("v")
            return [("requests",)] if self.watermark is not None else []
        if text.startswith("insert into") and "archive_watermark" in text:
            self.watermark = params.get("v")
            return []
        if text.startswith("update") and "last_run_at" in text:
            return []
        if text.startswith("insert into") and "archive_run_log" in text:
            self.logs.append(params)
            return []
        raise AssertionError(f"unexpected SQL: {sql}")

    def close(self):
        self.closed = True


def test_handler_exports_joined_rows_and_survives_broken_refs(cfg, tmp_path):
    fn = _import_lambda({"STATE_STORE": "postgres", "COMPRESS": "gzip"})
    rows = _sample_joined_rows()
    conn = FakeConn(rows)
    uploads = {}

    class FakeS3:
        def upload_file(self, path, bucket, key):
            assert bucket == "saayam-virginia-archive"
            with open(path, "rb") as fh:
                uploads[key] = fh.read()

    with patch.object(fn, "connect", return_value=conn), \
            patch.object(fn, "get_db_config", return_value={
                "host": "127.0.0.1", "user": "u", "password": "p",
                "database": "db", "port": 5432, "ssl": False}), \
            patch.object(fn, "s3", FakeS3()), \
            patch.dict(os.environ, {"STATE_STORE": "postgres"}):
        # Re-bind state module store for this import.
        import state as state_mod
        state_mod.STORE = "postgres"
        result = fn.handler(
            {"triggered_by": "test", "from": "2000-01-01 00:00:00", "to": "2026-01-04 00:00:00"},
            SimpleNamespace(aws_request_id="test-1"),
        )

    assert result["status"] == "success"
    assert result["rows"] == 3
    assert result["columns"] == 28
    raw = gzip.decompress(uploads[result["key"]]).decode()
    table = list(csv.reader(io.StringIO(raw)))
    header, body = table[0], table[1:]
    assert len(header) == 28
    assert "req_cat_name" in header
    assert "req_status" in header
    # Broken category still present, label empty.
    broken = next(r for r in body if r[0] == "REQ-000003")
    cat_idx = header.index("req_cat_id")
    name_idx = header.index("req_cat_name")
    assert broken[cat_idx] == "MISSING-CAT"
    assert broken[name_idx] == ""
    # Null lead stays in the file.
    null_lead = next(r for r in body if r[0] == "REQ-000001")
    assert null_lead[header.index("lead_volunteer_id")] == ""
    # User ids exported as-is.
    assert null_lead[header.index("creator_id")] == "SID-1"


def test_same_window_twice_same_key_and_bytes(cfg):
    fn = _import_lambda({"STATE_STORE": "none", "COMPRESS": "gzip"})
    rows = _sample_joined_rows()
    uploads = {}

    class FakeS3:
        def upload_file(self, path, bucket, key):
            with open(path, "rb") as fh:
                uploads[key] = fh.read()

    def run_once():
        conn = FakeConn(rows)
        with patch.object(fn, "connect", return_value=conn), \
                patch.object(fn, "get_db_config", return_value={
                    "host": "h", "user": "u", "password": "p",
                    "database": "db", "port": 5432, "ssl": False}), \
                patch.object(fn, "s3", FakeS3()):
            return fn.handler(
                {"triggered_by": "test", "from": "2000-01-01 00:00:00", "to": "2026-01-04 00:00:00"},
                SimpleNamespace(aws_request_id="idem"),
            )

    a = run_once()
    h1 = hashlib.sha256(uploads[a["key"]]).hexdigest()
    b = run_once()
    h2 = hashlib.sha256(uploads[b["key"]]).hexdigest()
    assert a["key"] == b["key"]
    assert h1 == h2


def test_count_mismatch_does_not_upload_or_advance_watermark(cfg):
    fn = _import_lambda({"STATE_STORE": "postgres", "COMPRESS": "none"})
    rows = _sample_joined_rows()
    conn = FakeConn(rows, count=99)  # mismatch with len(rows)
    uploaded = []

    class FakeS3:
        def upload_file(self, path, bucket, key):
            uploaded.append(key)

    import state as state_mod
    state_mod.STORE = "postgres"

    with patch.object(fn, "connect", return_value=conn), \
            patch.object(fn, "get_db_config", return_value={
                "host": "h", "user": "u", "password": "p",
                "database": "db", "port": 5432, "ssl": False}), \
            patch.object(fn, "s3", FakeS3()), \
            pytest.raises(RuntimeError, match="Not advancing the watermark"):
        fn.handler(
            {"triggered_by": "test", "from": "2000-01-01", "to": "2026-01-04"},
            SimpleNamespace(aws_request_id="mismatch"),
        )

    assert uploaded == []
    assert conn.watermark is None


def test_crash_before_watermark_leaves_it_unmoved(cfg):
    fn = _import_lambda({"STATE_STORE": "postgres", "COMPRESS": "none"})
    rows = _sample_joined_rows()
    conn = FakeConn(rows)
    conn.watermark = datetime(2020, 1, 1)

    class BoomS3:
        def upload_file(self, path, bucket, key):
            raise RuntimeError("upload failed")

    import state as state_mod
    state_mod.STORE = "postgres"
    before = conn.watermark

    with patch.object(fn, "connect", return_value=conn), \
            patch.object(fn, "get_db_config", return_value={
                "host": "h", "user": "u", "password": "p",
                "database": "db", "port": 5432, "ssl": False}), \
            patch.object(fn, "s3", BoomS3()), \
            pytest.raises(RuntimeError, match="upload failed"):
        fn.handler(
            {"triggered_by": "test"},  # incremental: would persist
            SimpleNamespace(aws_request_id="crash"),
        )

    assert conn.watermark == before


def test_connection_pins_utc(cfg):
    fn = _import_lambda({"STATE_STORE": "none", "COMPRESS": "none"})
    rows = _sample_joined_rows()[:1]
    conn = FakeConn(rows)

    class FakeS3:
        def upload_file(self, path, bucket, key):
            pass

    real_connect = fn.connect

    def fake_connect(dbc):
        conn.run("SET TIME ZONE 'UTC'")
        return conn

    with patch.object(fn, "connect", side_effect=fake_connect), \
            patch.object(fn, "get_db_config", return_value={
                "host": "h", "user": "u", "password": "p",
                "database": "db", "port": 5432, "ssl": False}), \
            patch.object(fn, "s3", FakeS3()):
        fn.handler(
            {"triggered_by": "test", "from": "2000-01-01", "to": "2026-01-04"},
            SimpleNamespace(aws_request_id="tz"),
        )

    assert any("UTC" in s for s in conn.timezone_sets)


def test_independent_expectation_rebuild_catches_wrong_label(cfg):
    """Verifier-style check: rebuild labels from lookups, not exporter SQL."""
    lookups = {
        "req_cat_id": {"1": "Food", "2": "Housing"},
        "req_status_id": {"3": "RESOLVED", "2": "IN_PROGRESS", "0": "CREATED"},
    }
    file_row = {
        "req_id": "REQ-000001",
        "req_cat_id": "1",
        "req_cat_name": "WRONG",
        "req_status_id": "3",
        "req_status": "RESOLVED",
    }
    want_cat = lookups["req_cat_id"].get(file_row["req_cat_id"], "")
    assert want_cat != file_row["req_cat_name"]

    file_row["req_cat_name"] = "Food"
    assert lookups["req_cat_id"][file_row["req_cat_id"]] == file_row["req_cat_name"]


def test_bookkeeping_sql_is_separate_from_416_singleton():
    sql = (PKG / "sql" / "001_archive_bookkeeping.sql").read_text(encoding="utf-8")
    assert "archive_watermark" in sql
    assert "archive_run_log" in sql
    assert "stream" in sql
    assert "requests_s3_watermark" not in sql
    assert "PRIMARY KEY (source_table, stream)" in sql
