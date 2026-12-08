"""Tests for stage 2 de-identification of the requests backup (#653).

No AWS: Comprehend is the replay client reading the recorded fixture, and S3
is a fake injected as the boto3 module.
"""

import csv
import gzip
import hashlib
import io
import json
import os
import sys
import types
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
PKG_DIR = TESTS_DIR.parent / "src" / "requests_deidentify"
FIXTURES = TESTS_DIR / "fixtures" / "requests_deidentify"

# replay_comprehend reads PII_SPANS_FILE at import time, so set it first.
os.environ["PII_SPANS_FILE"] = str(FIXTURES / "comprehend_spans.json")
sys.path.insert(0, str(PKG_DIR))

import deidentify  # noqa: E402
import lambda_function  # noqa: E402
import replay_comprehend  # noqa: E402

SALT = "test-salt"
SOURCE, DEST = "backup-bucket", "stakeholder-bucket"
KEY = "raw/requests/ingest_date=2026-12-01/requests_full.csv"
HASH_COLS = ["creator_id", "beneficiary_id", "lead_volunteer_id"]
SCRUB_COLS = ["req_subj", "req_desc", "audio_req_desc", "deletion_reason"]
LOC_COLS = ["req_loc", "created_loc"]
IGNORED = {"DATE_TIME", "AGE"}


# ------------------------------------------------------------------ helpers
def _rows(csv_text: str) -> list[dict]:
    """Parse CSV text into a list of dicts."""
    return list(csv.DictReader(io.StringIO(csv_text, newline="")))


def _header(csv_text: str) -> list[str]:
    """Return the header row of CSV text."""
    return next(csv.reader(io.StringIO(csv_text, newline="")))


def _to_csv(header: list[str], rows: list[dict]) -> str:
    """Write dict rows back to CSV text in the stage 1 format."""
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=header, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def _sha(value: str) -> str:
    """Expected hash for an ID, computed independently of the code under test."""
    return hashlib.sha256((value + SALT).encode("utf-8")).hexdigest()


class FakeS3:
    """Records every get/put call; serves objects from a dict keyed by (bucket, key)."""

    def __init__(self, objects: dict):
        self.objects = dict(objects)
        self.gets, self.puts = [], []

    def get_object(self, Bucket: str, Key: str) -> dict:
        """Return the stored object as a boto3-style response."""
        self.gets.append(Bucket)
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def put_object(self, Bucket: str, Key: str, Body: bytes) -> dict:
        """Store the object."""
        self.puts.append(Bucket)
        self.objects[(Bucket, Key)] = Body
        return {}


def _event(key: str = KEY, bucket: str = SOURCE) -> dict:
    """A minimal S3 put event."""
    return {"Records": [{"s3": {"bucket": {"name": bucket}, "object": {"key": key}}}]}


# ----------------------------------------------------------------- fixtures
@pytest.fixture(scope="module")
def sample_text() -> str:
    """The synthetic stage 1 backup export."""
    return (FIXTURES / "sample_backup_export.csv").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def config() -> dict:
    """The shipped config.json."""
    return lambda_function.load_config()


@pytest.fixture(scope="module")
def client():
    """Replay Comprehend client built the same way the handler builds it."""
    return replay_comprehend.build()


@pytest.fixture(scope="module")
def output(sample_text, config, client) -> str:
    """The de-identified sample, computed once."""
    return deidentify.deidentify_csv(sample_text, config, client, SALT)


@pytest.fixture
def handler_env(monkeypatch, sample_text):
    """Environment and fake S3 for the Lambda handler. Returns the fake."""
    monkeypatch.setenv("SOURCE_BUCKET", SOURCE)
    monkeypatch.setenv("DEST_BUCKET", DEST)
    monkeypatch.setenv("HASH_SALT", SALT)
    monkeypatch.setenv("PII_BACKEND", "replay")
    fake = FakeS3({(SOURCE, KEY): sample_text.encode("utf-8"),
                   (SOURCE, KEY + ".gz"): gzip.compress(sample_text.encode("utf-8"))})
    monkeypatch.setitem(sys.modules, "boto3", types.SimpleNamespace(client=lambda name: fake))
    return fake


# ---------------------------------------------------------------- free text
def test_recording_covers_every_scrubbed_value(sample_text, client):
    """detect_patterns_comprehend swallows NotRecorded, so check coverage explicitly."""
    for row in _rows(sample_text):
        for col in SCRUB_COLS:
            if row[col].strip():
                assert client.covers(row[col]), f"{col} not in recording"


def test_no_pii_survives_in_free_text(sample_text, output, client):
    """Every pattern hit and every non-ignored Comprehend entity is gone from the output."""
    detectors = deidentify.comprehend_pii._D
    checked = 0
    for before, after in zip(_rows(sample_text), _rows(output)):
        for col in ("req_subj", "req_desc"):
            text = before[col]
            entities = client.detect_pii_entities(Text=text)["Entities"]
            spans = [(e["BeginOffset"], e["EndOffset"]) for e in entities if e["Type"] not in IGNORED]
            spans += [(s, e) for s, e, _ in detectors.detect_patterns(text)]
            for s, e in spans:
                assert text[s:e] not in after[col], f"{col}: PII survived"
                checked += 1
            assert detectors.detect_patterns(after[col]) == []
    assert checked > 100


def test_date_time_is_not_masked_by_default(sample_text, output):
    """'Friday' and '5pm' are DATE_TIME, which config ignores."""
    for word in ("Friday", "5pm"):
        pairs = [(b["req_desc"], a["req_desc"]) for b, a in zip(_rows(sample_text), _rows(output))
                 if word in b["req_desc"]]
        assert pairs, f"sample has no {word!r}"
        assert all(word in after for _, after in pairs)
    assert "[DATE_TIME]" not in output and "[AGE]" not in output


def test_date_of_birth_still_masked_when_also_date_time(sample_text, output):
    """A DOB tagged DATE_TIME by Comprehend is still masked by the DOB pattern."""
    for before, after in zip(_rows(sample_text), _rows(output)):
        if "03/14/1961" in before["req_desc"]:
            assert "03/14/1961" not in after["req_desc"]
            assert "[DOB]" in after["req_desc"]
            return
    pytest.fail("sample has no 03/14/1961")


def test_blank_free_text_skips_detector(sample_text, config):
    """Blank values are passed through without calling the client."""
    class Boom:
        def detect_pii_entities(self, Text, LanguageCode="en"):
            raise AssertionError("detector called")

    header = _header(sample_text)
    row = {c: "" for c in header}
    row["deletion_reason"] = "   "
    out = _rows(deidentify.deidentify_csv(_to_csv(header, [row]), config, Boom(), SALT))
    assert out[0]["deletion_reason"] == "   " and out[0]["audio_req_desc"] == ""


# ---------------------------------------------------------------------- IDs
def test_ids_are_hashed_with_salt(sample_text, output):
    """Non-empty IDs become sha256(value + salt); empty stays empty."""
    empties = 0
    for before, after in zip(_rows(sample_text), _rows(output)):
        for col in HASH_COLS:
            if before[col]:
                assert after[col] == _sha(before[col])
                assert len(after[col]) == 64 and after[col] == after[col].lower()
            else:
                assert after[col] == ""
                empties += 1
    assert empties > 0


def test_ids_hash_consistently_across_rows(sample_text, output):
    """The same input ID always maps to the same hash."""
    seen = {}
    for before, after in zip(_rows(sample_text), _rows(output)):
        for col in HASH_COLS:
            if before[col]:
                assert seen.setdefault(before[col], after[col]) == after[col]
    assert len(seen) < sum(1 for r in _rows(sample_text) for c in HASH_COLS if r[c])


# ---------------------------------------------------------------- locations
def test_locations_rounded_to_one_decimal(sample_text, output):
    """req_loc keeps POINT(lon lat) with both numbers at one decimal place."""
    hits = 0
    for before, after in zip(_rows(sample_text), _rows(output)):
        if before["req_loc"]:
            lon, lat = before["req_loc"][6:-1].split(" ")
            assert after["req_loc"] == f"POINT({float(lon):.1f} {float(lat):.1f})"
            hits += 1
        else:
            assert after["req_loc"] == ""
    assert hits > 0


def test_coarsen_rounds_half_up_and_keeps_empty(sample_text, config, client):
    """created_loc is empty in the sample, so check it on a constructed row."""
    header = _header(sample_text)
    row = {c: "" for c in header}
    row["created_loc"] = "POINT(-112.05 33.45)"
    out = _rows(deidentify.deidentify_csv(_to_csv(header, [row]), config, client, SALT))
    assert out[0]["created_loc"] == "POINT(-112.1 33.5)"
    assert out[0]["req_loc"] == ""


def test_malformed_location_raises_without_value(sample_text, config, client):
    """A location that is not POINT(lon lat) fails closed and the error hides the value."""
    header = _header(sample_text)
    row = {c: "" for c in header}
    row["req_loc"] = "33.4483771,-112.0740373"
    with pytest.raises(ValueError, match="row 2, req_loc") as exc:
        deidentify.deidentify_csv(_to_csv(header, [row]), config, client, SALT)
    assert "33.448" not in str(exc.value)


# -------------------------------------------------------- columns and order
def test_doc_link_dropped_and_order_kept(sample_text, output):
    """req_doc_link is gone; every other column stays, in the original order."""
    expected = [c for c in _header(sample_text) if c != "req_doc_link"]
    assert _header(output) == expected
    assert len(expected) == 27


def test_unlisted_columns_unchanged(sample_text, output, config):
    """Columns not in config pass through byte for byte."""
    unlisted = [c for c in _header(sample_text) if c not in config["columns"]]
    assert len(unlisted) == 18
    before, after = _rows(sample_text), _rows(output)
    assert len(before) == len(after) == 144
    for b, a in zip(before, after):
        assert all(b[c] == a[c] for c in unlisted)


def test_unknown_config_column_rejected(sample_text, client):
    """A typo in config is an error, not a silently unprotected column."""
    with pytest.raises(ValueError, match="creater_id"):
        deidentify.deidentify_csv(sample_text, {"columns": {"creater_id": "hash"}}, client, SALT)


# -------------------------------------------------------------- determinism
def test_rerun_is_byte_identical(sample_text, config, client, output):
    """Running again on the same input gives the same bytes."""
    assert deidentify.deidentify_csv(sample_text, config, client, SALT) == output


# --------------------------------------------------------------------- salt
def test_empty_salt_raises(sample_text, config, client):
    """deidentify_csv refuses to run without a salt."""
    with pytest.raises(ValueError, match="HASH_SALT"):
        deidentify.deidentify_csv(sample_text, config, client, "")


def test_handler_missing_hash_salt_raises(handler_env, monkeypatch):
    """The handler raises a clear error and touches no bucket."""
    monkeypatch.delenv("HASH_SALT")
    with pytest.raises(RuntimeError, match="HASH_SALT is not set"):
        lambda_function.lambda_handler(_event(), None)
    assert handler_env.gets == [] and handler_env.puts == []


# ------------------------------------------------------------------ handler
def test_handler_reads_source_writes_dest(handler_env, output):
    """One read from SOURCE_BUCKET, one write to DEST_BUCKET, same key, source untouched."""
    original = handler_env.objects[(SOURCE, KEY)]
    result = lambda_function.lambda_handler(_event(), None)
    assert handler_env.gets == [SOURCE] and handler_env.puts == [DEST]
    assert handler_env.objects[(DEST, KEY)].decode("utf-8") == output
    assert handler_env.objects[(SOURCE, KEY)] == original
    assert result["objects"] == 1


def test_handler_decodes_url_encoded_key(handler_env, sample_text):
    """S3 event keys are URL-encoded."""
    handler_env.objects[(SOURCE, "raw/a b.csv")] = sample_text.encode("utf-8")
    lambda_function.lambda_handler(_event("raw/a+b.csv"), None)
    assert (DEST, "raw/a b.csv") in handler_env.objects


def test_handler_gzip_round_trip_is_deterministic(handler_env, output):
    """A .gz key is unzipped, de-identified and rezipped to identical bytes each run."""
    lambda_function.lambda_handler(_event(KEY + ".gz"), None)
    first = handler_env.objects[(DEST, KEY + ".gz")]
    lambda_function.lambda_handler(_event(KEY + ".gz"), None)
    assert handler_env.objects[(DEST, KEY + ".gz")] == first
    assert gzip.decompress(first).decode("utf-8") == output


def test_handler_refuses_same_bucket(handler_env, monkeypatch):
    """SOURCE_BUCKET == DEST_BUCKET would overwrite the backup."""
    monkeypatch.setenv("DEST_BUCKET", SOURCE)
    with pytest.raises(RuntimeError, match="Refusing to run"):
        lambda_function.lambda_handler(_event(), None)
    assert handler_env.gets == [] and handler_env.puts == []


def test_handler_refuses_event_from_other_bucket(handler_env):
    """An event for any bucket other than SOURCE_BUCKET is rejected before reading."""
    with pytest.raises(RuntimeError, match="expected SOURCE_BUCKET"):
        lambda_function.lambda_handler(_event(bucket=DEST), None)
    assert handler_env.gets == [] and handler_env.puts == []


def test_config_is_valid_json_with_expected_rules():
    """config.json holds the free-text list and ignored types, not the code."""
    cfg = json.loads((PKG_DIR / "config.json").read_text(encoding="utf-8"))
    assert [c for c, a in cfg["columns"].items() if a == "scrub"] == SCRUB_COLS
    assert cfg["ignored_entity_types"] == ["DATE_TIME", "AGE"]
