"""Tests for the stage 2 requests de-identification Lambda (issue #653).

Runs offline: S3 is an in-memory fake and Comprehend is the recorded kit from
the issue. All names, numbers and addresses are invented.
"""
import csv
import gzip
import importlib.util
import io
import json
import struct
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
LAMBDA_DIR = TESTS.parent / "src" / "requests_deidentified_export"
FIXTURES = TESTS / "fixtures" / "requests_deidentified_export"
sys.path.insert(0, str(LAMBDA_DIR))     # the Lambda package is flat, so its modules import each other by name

import deidentify  # noqa: E402
import replay_comprehend  # noqa: E402

# Loaded under its own name because other Lambdas also have a lambda_function.py.
_spec = importlib.util.spec_from_file_location("deidentified_export_lambda", LAMBDA_DIR / "lambda_function.py")
handler = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(handler)

KEY = "backup/requests/ingest_date=2026-12-01/requests_20260901T000000_20261201T000000.csv.gz"
OUTPUT_KEY = "deidentified/requests/ingest_date=2026-12-01/requests_20260901T000000_20261201T000000.csv.gz"
SAMPLE = (FIXTURES / "sample_backup_export.csv").read_bytes().decode("utf-8")
PHOENIX_WKT = "POINT(-112.0740373 33.4483771)"
PHOENIX_EWKB = (struct.pack("<BII", 1, 0x20000001, 4326) + struct.pack("<2d", -112.0740373, 33.4483771)).hex()


class FakeComprehend:
    """Returns the given (substring, type) pairs wherever they occur in the text."""

    def __init__(self, *entities, error=None):
        self.entities, self.error, self.calls = entities, error, []

    def detect_pii_entities(self, Text, LanguageCode):
        self.calls.append(Text)
        if self.error:
            raise self.error
        return {"Entities": [
            {"BeginOffset": Text.index(value), "EndOffset": Text.index(value) + len(value), "Type": kind}
            for value, kind in self.entities if value in Text]}


class FakeS3:
    """In-memory S3 that records reads and writes."""

    def __init__(self, objects):
        self.objects, self.reads, self.writes = dict(objects), [], []

    def get_object(self, Bucket, Key):
        self.reads.append((Bucket, Key))
        return {"Body": io.BytesIO(self.objects[Bucket, Key])}

    def put_object(self, Bucket, Key, Body, **_):
        self.writes.append((Bucket, Key))
        self.objects[Bucket, Key] = Body


@pytest.fixture
def config():
    return handler.load_config()


@pytest.fixture
def replay():
    return replay_comprehend.ReplayComprehend(FIXTURES / "comprehend_spans.json")


@pytest.fixture
def s3(monkeypatch):
    """Environment and fake S3 holding the sample export under KEY."""
    fake = FakeS3({("backup", KEY): gzip.compress(SAMPLE.encode("utf-8"))})
    monkeypatch.setenv("BACKUP_BUCKET", "backup")
    monkeypatch.setenv("STAKEHOLDER_BUCKET", "stakeholder")
    monkeypatch.setenv("PII_BACKEND", "replay")
    monkeypatch.setattr(replay_comprehend, "SPANS_FILE", str(FIXTURES / "comprehend_spans.json"))
    monkeypatch.setattr(handler, "create_s3_client", lambda: fake)
    return fake


def s3_event(key=KEY, bucket="backup"):
    return {"Records": [{"s3": {"bucket": {"name": bucket}, "object": {"key": key.replace("=", "%3D")}}}]}


def export(**values):
    """A one-row stage 1 export with every column blank except `values`."""
    header = next(csv.reader([SAMPLE.splitlines()[0]]))
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, header, restval="")
    writer.writeheader()
    writer.writerow(values)
    return out.getvalue()


def rows_of(text):
    return list(csv.DictReader(io.StringIO(text, newline="")))


# ---------------------------------------------------------------- full sample

def test_sample_row_count_columns_and_order(config, replay):
    output, count = deidentify.deidentify_csv(SAMPLE, config, replay)
    source, result = rows_of(SAMPLE), rows_of(output)
    assert count == len(source) == len(result) == 144
    assert list(result[0]) == [c for c in source[0] if config["columns"][c] != "drop"]
    for before, after in zip(source, result):
        for column, action in config["columns"].items():
            if action == "keep":
                assert after[column] == before[column]


def test_sample_contains_no_user_ids_contacts_or_exact_points(config, replay):
    output, _ = deidentify.deidentify_csv(SAMPLE, config, replay)
    for leaked in ("SID-", "REQ-", "@", "(480) 555-0142", "Evergreen", "Venkataraman", "123-45-6789",
                   "-112.0740373"):
        assert leaked in SAMPLE
        assert leaked not in output


def test_every_comprehend_entity_is_masked_unless_ignored(config, replay):
    """Stands in for a recall check: no recorded entity text may survive."""
    ignored = set(config["ignored_entity_types"])
    checked = 0
    for row in rows_of(SAMPLE):
        text = row["req_desc"]
        scrubbed = deidentify.scrub_text(text, replay, ignored)
        for entity in replay.detect_pii_entities(Text=text)["Entities"]:
            if entity["Type"] not in ignored:
                assert text[entity["BeginOffset"]:entity["EndOffset"]] not in scrubbed
                checked += 1
    assert checked > 50


# ----------------------------------------------------------------- free text

def test_ignored_types_come_from_config():
    text = "Ride to dialysis on Friday"
    client = FakeComprehend(("Friday", "DATE_TIME"))
    assert deidentify.scrub_text(text, client, {"DATE_TIME"}) == text
    assert deidentify.scrub_text(text, client) == "Ride to dialysis on [DATE_TIME]"


@pytest.mark.parametrize("date_of_birth, text", [
    ("1980-03-04", "DOB: 1980-03-04"),
    ("03/04/1980", "My date of birth is 03/04/1980"),
    ("March 4, 1980", "I was born on March 4, 1980"),
    ("4th March 1980", "born 4th March 1980"),
    ("4 de marzo de 1980", "fecha de nacimiento: 4 de marzo de 1980"),
])
def test_date_of_birth_is_masked_even_though_date_time_is_ignored(date_of_birth, text):
    client = FakeComprehend((date_of_birth, "DATE_TIME"))
    assert deidentify.scrub_text(text, client, {"DATE_TIME"}) == text.replace(date_of_birth, "[DOB]")


@pytest.mark.parametrize("text, expected", [
    ("See REQ-00-000-000-9001 from SID-00-000-000-900", "See [ID] from [ID]"),
    ("Form at https://example.org/f?id=7.", "Form at [URL]."),
    ("Pin 33.4483771, -112.0740373 please", "Pin [LOCATION] please"),
    ("Please call me back on 480-555-0198", "Please call me back on [PHONE]"),
    ("Rent is $1,450 and we need 3.5 hours", "Rent is $1,450 and we need 3.5 hours"),
])
def test_local_rules(text, expected):
    assert deidentify.scrub_text(text, FakeComprehend()) == expected


def test_blank_text_is_not_sent_and_repeats_are_sent_once(config):
    client = FakeComprehend()
    deidentify.deidentify_csv(export(req_subj="Need food", req_desc="Need food", deletion_reason=" "), config, client)
    assert client.calls == ["Need food"]


# ------------------------------------------------------- locations and dates

@pytest.mark.parametrize("value, expected", [
    (PHOENIX_WKT, "POINT(-112.1 33.4)"),
    (PHOENIX_EWKB, "POINT(-112.1 33.4)"),
    (PHOENIX_EWKB.upper(), "POINT(-112.1 33.4)"),
    ((struct.pack(">BI", 0, 1) + struct.pack(">2d", 77.5946, 12.9716)).hex(), "POINT(77.6 13.0)"),
    ("SRID=4326;POINT(77.5946 12.9716)", "POINT(77.6 13.0)"),
    ("POINT(-0.01 0.01)", "POINT(0.0 0.0)"),
    ("POINT EMPTY", ""),
    ((struct.pack("<BI", 1, 1) + struct.pack("<2d", float("nan"), float("nan"))).hex(), ""),
    ("", ""),
])
def test_location_is_coarsened_from_wkt_and_ewkb(value, expected):
    assert deidentify.coarsen_location(value, 1) == expected


@pytest.mark.parametrize("value", [
    "Phoenix", "POINT(1)", "POINT(200 10)", "zz", "01", "05" + PHOENIX_EWKB[2:], PHOENIX_EWKB[:-2],
    (struct.pack("<BII", 1, 0x20000001, 3857) + struct.pack("<2d", 1, 1)).hex(),
    (struct.pack("<BI", 1, 2) + struct.pack("<2d", 1, 1)).hex(),
])
def test_unreadable_location_is_rejected(value):
    with pytest.raises(ValueError):
        deidentify.coarsen_location(value, 1)


def test_dates_lose_their_time():
    assert deidentify.date_only("2026-09-01 08:00:00") == "2026-09-01"
    assert deidentify.date_only("2026-09-01T08:00:00.123456+00:00") == "2026-09-01"
    assert deidentify.date_only("") == ""
    for bad in ("yesterday", "2026-13-01"):
        with pytest.raises(ValueError):
            deidentify.date_only(bad)


# ---------------------------------------------------------------- fails closed

def test_schema_changes_are_rejected(config):
    with pytest.raises(deidentify.DeidentifyError, match="no rule for .'phone'"):
        deidentify.check_config(config, [*config["columns"], "phone"])
    with pytest.raises(deidentify.DeidentifyError, match="missing from export .'req_id'"):
        deidentify.check_config(config, list(config["columns"])[1:])
    with pytest.raises(deidentify.DeidentifyError, match="duplicate"):
        deidentify.check_config(config, [*config["columns"], "req_id"])


def test_invalid_config_is_rejected(config):
    header = list(config["columns"])
    with pytest.raises(deidentify.DeidentifyError, match="location_decimals"):
        deidentify.check_config({**config, "location_decimals": 6}, header)
    with pytest.raises(deidentify.DeidentifyError, match="unknown actions"):
        deidentify.check_config({**config, "columns": {**config["columns"], "req_id": "kepe"}}, header)


def test_short_row_is_rejected(config):
    with pytest.raises(deidentify.DeidentifyError, match="row 1: expected 28 fields, found 2"):
        deidentify.deidentify_csv(SAMPLE.splitlines()[0] + "\r\na,b\r\n", config, FakeComprehend())


def test_error_names_the_cell_but_not_its_contents(config, replay):
    with pytest.raises(deidentify.DeidentifyError) as caught:
        deidentify.deidentify_csv(export(req_desc="Amara Okafor needs a ride"), config, replay)
    assert str(caught.value) == "row 1, column req_desc: NotRecorded"


def test_comprehend_failure_publishes_nothing(s3, monkeypatch):
    error = RuntimeError("Rate exceeded")
    error.response = {"Error": {"Code": "ThrottlingException"}}
    monkeypatch.setattr(replay_comprehend, "build", lambda: FakeComprehend(error=error))
    with pytest.raises(deidentify.DeidentifyError, match="ThrottlingException"):
        handler.lambda_handler(s3_event(), None)
    assert s3.writes == []


# --------------------------------------------------------------------- handler

def test_handler_reads_backup_and_writes_only_to_stakeholder(s3, capsys):
    result = handler.lambda_handler(s3_event(), None)
    assert result == {"processed": [{"key": OUTPUT_KEY, "rows": 144}]}
    assert s3.reads == [("backup", KEY)]
    assert s3.writes == [("stakeholder", OUTPUT_KEY)]
    log = json.loads(capsys.readouterr().out)
    assert log == {"event": "deidentified", "source": KEY, "output": OUTPUT_KEY, "rows": 144}


def test_rerun_is_byte_identical(s3):
    handler.lambda_handler(s3_event(), None)
    first = s3.objects["stakeholder", OUTPUT_KEY]
    handler.lambda_handler({"key": KEY}, None)          # manual regeneration
    assert s3.objects["stakeholder", OUTPUT_KEY] == first
    assert first[4:8] == b"\0\0\0\0"                    # no timestamp in the gzip header


def test_handler_accepts_uncompressed_csv(s3):
    key = KEY[:-len(".gz")]
    s3.objects["backup", key] = SAMPLE.encode("utf-8")
    handler.lambda_handler(s3_event(key), None)
    plain = s3.objects["stakeholder", OUTPUT_KEY[:-len(".gz")]]
    handler.lambda_handler(s3_event(), None)
    assert plain == gzip.decompress(s3.objects["stakeholder", OUTPUT_KEY])


def test_handler_ignores_s3_test_event():
    assert handler.lambda_handler({"Event": "s3:TestEvent"}, None) == {"processed": []}


@pytest.mark.parametrize("event", [
    s3_event(bucket="stakeholder"), s3_event("deidentified/requests/x.csv"), {"key": "backup/requests/x.json"},
])
def test_handler_rejects_unexpected_objects(s3, event):
    with pytest.raises(ValueError):
        handler.lambda_handler(event, None)
    assert s3.reads == s3.writes == []


def test_handler_rejects_a_shared_bucket(s3, monkeypatch):
    monkeypatch.setenv("STAKEHOLDER_BUCKET", "backup")
    with pytest.raises(ValueError, match="different"):
        handler.lambda_handler(s3_event(), None)


def test_backend_is_chosen_by_environment(monkeypatch):
    monkeypatch.setenv("PII_BACKEND", "other")
    with pytest.raises(ValueError, match="replay or live"):
        replay_comprehend.build()
