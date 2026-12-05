"""Synthetic, offline checks for issue #653's stakeholder archive stage."""

import csv
import gzip
import io
import os
from pathlib import Path
from unittest.mock import Mock

import pytest

from src.requests_deidentified.lambda_function import (
    INPUT_COLUMNS, OUTPUT_COLUMNS, deidentify, process_records,
)
from src.requests_deidentified.privacy import broad_location, mask_text
from src.requests_deidentified.replay_comprehend import NotRecorded, ReplayComprehend


class S3Error(Exception):
    def __init__(self, code):
        self.response = {"Error": {"Code": code}}


def backup_row(**changes):
    row = {column: "" for column in INPUT_COLUMNS}
    row.update({
        "req_id": "REQ-001", "creator_id": "SID-001", "beneficiary_id": "SID-002",
        "lead_volunteer_id": "SID-003", "req_cat_id": "1.3", "req_cat_name": "FOOD",
        "req_for_id": "1", "req_for": "OTHER", "req_islead_id": "1",
        "req_islead": "YES", "req_type_id": "1", "req_type": "HELP",
        "req_priority_id": "2", "req_priority": "HIGH", "req_status_id": "1",
        "req_status": "OPEN", "req_subj": "Food for Ana García",
        "req_desc": "Call (512) 555-0100 in Texas", "req_doc_link": "private URL",
        "audio_req_desc": "private audio", "deletion_reason": "private note",
        "req_loc": "POINT(-97.7431 30.2672)", "created_loc": "POINT(-120 36)",
        "iscalamity": "False", "to_public": "True",
        "submission_date": "2026-11-01 12:30:00", "serviced_date": "",
        "last_updated_at": "2026-11-03 10:23:02",
    })
    row.update(changes)
    return row


def csv_file(rows, columns=None):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=columns or sorted(INPUT_COLUMNS))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def providers():
    comprehend, places = Mock(), Mock()

    def entities(Text, LanguageCode):
        found = []
        if "Ana García" in Text:
            start = Text.index("Ana García")
            found.append({"Type": "NAME", "BeginOffset": start, "EndOffset": start + 10})
        if "Texas" in Text:
            start = Text.index("Texas")
            found.append({"Type": "ADDRESS", "BeginOffset": start, "EndOffset": start + 5})
        return {"Entities": found}

    comprehend.detect_pii_entities.side_effect = entities
    places.reverse_geocode.return_value = {"ResultItems": [{"Address": {
        "Region": {"Name": "Texas"}, "Country": {"Name": "United States"},
    }}]}
    return comprehend, places


def s3_record(key="backup/requests/ingest_date=2026-11-04/requests.csv.gz",
              bucket="backup-bucket"):
    return {"s3": {"bucket": {"name": bucket}, "object": {"key": key}}}


def test_gzip_transform_masks_and_drops_columns():
    comprehend, places = providers()
    raw = gzip.compress(csv_file([backup_row()]), mtime=0)
    first = deidentify(raw, True, comprehend, places)
    second = deidentify(raw, True, comprehend, places)
    assert first == second
    reader = csv.DictReader(io.StringIO(gzip.decompress(first).decode()))
    assert tuple(reader.fieldnames) == OUTPUT_COLUMNS
    row, = reader
    assert row["req_subj"] == "Food for [NAME]"
    assert row["req_desc"] == "Call [PHONE] in Texas"
    assert row["req_loc"] == "Texas"
    assert row["submission_date"] == "2026-11-01"
    assert row["serviced_date"] == ""
    assert row["req_cat_name"] == "FOOD"
    for private in ("req_id", "creator_id", "beneficiary_id", "lead_volunteer_id",
                    "req_doc_link", "audio_req_desc", "deletion_reason", "created_loc"):
        assert private not in row


@pytest.mark.parametrize("bad", [
    csv_file([backup_row()], sorted(INPUT_COLUMNS) + ["new_private_column"]),
    csv_file([backup_row()]).replace(b"REQ-001", b"REQ-001,extra", 1),
    b"req_id\nREQ-001\n",
])
def test_unknown_or_broken_schema_fails_closed(bad):
    comprehend, places = providers()
    with pytest.raises(ValueError):
        deidentify(bad, False, comprehend, places)


def test_missing_and_invalid_locations_return_blank():
    places = Mock()
    assert broad_location("", places) == ("", "")
    assert broad_location("POINT(181 35)", places) == ("", "")
    places.reverse_geocode.assert_not_called()


@pytest.mark.parametrize(("text", "expected"), [
    ("Email ana@example.org", "Email [EMAIL]"),
    ("Call +1 512-555-0100", "Call [PHONE]"),
    ("SSN 123-45-6789", "SSN [ID]"),
    ("DOB: 1990-11-05", "DOB: [DOB]"),
    ("Mail to 123 Main Street, Apt 4", "Mail to [ADDRESS]"),
    ("Pickup at POINT(-97.7431 30.2672)", "Pickup at [LOCATION]"),
    ("Family of 5 needs help Tuesday", "Family of 5 needs help Tuesday"),
])
def test_local_redaction(text, expected):
    comprehend = Mock()
    comprehend.detect_pii_entities.return_value = {"Entities": []}
    assert mask_text(text, comprehend) == expected


def test_provider_failure_prevents_publication():
    comprehend, places = providers()
    comprehend.detect_pii_entities.side_effect = RuntimeError("service unavailable")
    s3 = Mock()
    s3.get_object.return_value = {"Body": io.BytesIO(csv_file([backup_row()]))}
    with pytest.raises(RuntimeError):
        process_records([s3_record(key="backup/requests/requests.csv")], s3,
                        "backup-bucket", "stakeholder-bucket", comprehend, places)
    s3.put_object.assert_not_called()


def test_s3_destination_and_replay_condition():
    comprehend, places = providers()
    raw = gzip.compress(csv_file([backup_row()]), mtime=0)
    s3 = Mock()
    s3.get_object.return_value = {"Body": io.BytesIO(raw)}
    process_records([s3_record()], s3, "backup-bucket", "stakeholder-bucket",
                    comprehend, places)
    args = s3.put_object.call_args.kwargs
    assert args["Bucket"] == "stakeholder-bucket"
    assert args["Key"].startswith("requests/v1/")
    assert args["IfNoneMatch"] == "*"
    assert args["ContentEncoding"] == "gzip"
    assert args["Body"] == deidentify(raw, True, comprehend, places)
    with pytest.raises(ValueError):
        process_records([s3_record()], s3, "backup-bucket", "backup-bucket",
                        comprehend, places)
    with pytest.raises(ValueError):
        process_records([s3_record(bucket="wrong")], s3, "backup-bucket",
                        "stakeholder-bucket", comprehend, places)


def test_existing_output_is_not_replaced_on_replay():
    comprehend, places = providers()
    raw = csv_file([backup_row()])
    s3 = Mock()
    s3.get_object.return_value = {"Body": io.BytesIO(raw)}
    s3.put_object.side_effect = S3Error("PreconditionFailed")
    event = s3_record(key="backup/requests/requests.csv")
    event["s3"]["object"]["versionId"] = "version-1"
    process_records([event], s3, "backup-bucket", "stakeholder-bucket",
                    comprehend, places)
    s3.get_object.assert_called_once_with(
        Bucket="backup-bucket", Key="backup/requests/requests.csv", VersionId="version-1")
    assert s3.put_object.call_args.kwargs["IfNoneMatch"] == "*"


def test_other_upload_errors_propagate():
    comprehend, places = providers()
    s3 = Mock()
    s3.get_object.return_value = {"Body": io.BytesIO(csv_file([backup_row()]))}
    s3.put_object.side_effect = S3Error("AccessDenied")
    with pytest.raises(S3Error):
        process_records([s3_record(key="backup/requests/requests.csv")], s3,
                        "backup-bucket", "stakeholder-bucket", comprehend, places)

def test_official_offline_kit():
    kit_dir = os.getenv("TASK653_KIT_DIR")
    if not kit_dir:
        pytest.skip("Set TASK653_KIT_DIR to the extracted Saayam offline kit")
    kit = Path(kit_dir)
    client = ReplayComprehend(kit / "comprehend_spans.json")
    _, places = providers()
    raw = (kit / "sample_backup_export.csv").read_bytes()
    places.reverse_geocode.return_value = {"ResultItems": [{"Address": {
        "Region": {"Name": "Arizona"},
    }}]}
    transformed = deidentify(raw, False, client, places)
    assert transformed == deidentify(raw, False, client, places)
    reader = csv.DictReader(io.StringIO(transformed.decode()))
    rows = list(reader)
    assert tuple(reader.fieldnames) == OUTPUT_COLUMNS
    assert len(rows) == 144
    assert rows[0]["req_loc"] == "Arizona"
    for column in ("req_subj", "req_desc"):
        assert "[PHONE]" in rows[0][column]
        assert "Friday" in rows[0][column]
        assert "480" not in rows[0][column]
    with pytest.raises(NotRecorded):
        deidentify(csv_file([backup_row()]), False, client, places)


def test_unconfigured_text_is_blank(monkeypatch):
    monkeypatch.setattr(
        "src.requests_deidentified.lambda_function.load_policy",
        lambda: ({"req_desc"}, {"DATE_TIME", "AGE"}),
    )
    comprehend, places = providers()
    raw = deidentify(csv_file([backup_row()]), False, comprehend, places)
    row, = csv.DictReader(io.StringIO(raw.decode()))
    assert row["req_subj"] == ""
    assert row["req_desc"] == "Call [PHONE] in Texas"
