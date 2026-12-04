import csv
import gzip
import io
import os
import unittest
from hashlib import sha256
from unittest.mock import Mock, patch
from urllib.parse import quote_plus

import pytest
from botocore.exceptions import ClientError

from src.requests_deidentification.lambda_function import deidentify, lambda_handler, process_records
from src.requests_deidentification.privacy import broad_location, mask_text


HEADER = (
    "req_id,creator_id,beneficiary_id,lead_volunteer_id,"
    "req_cat_id,req_cat_name,req_for_id,req_for,req_islead_id,req_islead,"
    "req_type_id,req_type,req_priority_id,req_priority,req_status_id,req_status,"
    "req_subj,req_desc,req_doc_link,audio_req_desc,deletion_reason,"
    "req_loc,created_loc,iscalamity,to_public,submission_date,serviced_date,last_updated_at"
)
ROW = (
    '101,2,3,4,5,"Café, food",1,SELF,1,YES,1,HELP,1,HIGH,1,OPEN,'
    '"Food for Ana García","Needs food in Texas\nCall (512) 555-0100",https://example.com/private,audio,notes,'
    'POINT(-97.7431 30.2672),POINT(-120.4321 36.78),true,false,'
    '2026-11-01 12:30:00,,2026-11-03 10:23:02'
)
KEY = "backup/requests/ingest_date=2026-11-04/requests_1_2.csv.gz"


def record(bucket="backup-bucket", key=KEY):
    return {"s3": {"bucket": {"name": bucket}, "object": {"key": quote_plus(key)}}}


def entity(text, value, kind):
    start = text.index(value)
    return {"Type": kind, "BeginOffset": start, "EndOffset": start + len(value)}


def providers():
    comprehend, places = Mock(), Mock()
    comprehend.detect_pii_entities.side_effect = lambda Text, LanguageCode: {
        "Entities": [entity(Text, value, kind) for value, kind in (
            ("Ana García", "NAME"), ("Texas", "ADDRESS"),
        ) if value in Text],
    }
    places.reverse_geocode.return_value = {"ResultItems": [{"Address": {
        "Region": {"Name": "Texas"}, "Country": {"Name": "United States"},
        "Locality": "Austin", "Label": "123 Main Street, Austin",
    }}]}
    return comprehend, places


class RequestsDeidentificationTest(unittest.TestCase):
    def setUp(self):
        self.comprehend, self.places = providers()

    def test_replays_same_file_to_same_key_and_bytes(self):
        data = gzip.compress(f"{HEADER}\n{ROW}\n".encode(), mtime=0)
        s3 = Mock()
        s3.get_object.side_effect = lambda **_: {"Body": io.BytesIO(data)}

        clients = {"s3": s3, "comprehend": self.comprehend, "geo-places": self.places}
        with patch("boto3.client", side_effect=clients.__getitem__), patch.dict(
            os.environ, BACKUP_BUCKET="backup-bucket", STAKEHOLDER_BUCKET="stakeholder-bucket",
        ):
            for _ in range(2):
                self.assertEqual(lambda_handler({"Records": [record()]}, None), {"processed": 1})

        self.assertEqual(s3.get_object.call_count, 2)
        s3.get_object.assert_called_with(Bucket="backup-bucket", Key=KEY)
        first, second = s3.put_object.call_args_list
        self.assertEqual(first, second)
        self.assertEqual(first.kwargs["Bucket"], "stakeholder-bucket")
        self.assertEqual(first.kwargs["Key"], (
            f"requests/v1/{sha256(data).hexdigest()}/ingest_date=2026-11-04/requests_1_2.csv.gz"
        ))
        self.assertEqual(first.kwargs["IfNoneMatch"], "*")
        self.assertEqual(first.kwargs["ContentEncoding"], "gzip")
        raw_csv = gzip.decompress(first.kwargs["Body"]).decode()
        row, = csv.DictReader(io.StringIO(raw_csv))
        self.assertEqual(row["req_cat_name"], "Café, food")
        self.assertEqual(row["req_loc"], "Texas")
        self.assertEqual(row["req_subj"], "Food for [REDACTED]")
        self.assertEqual(row["req_desc"], "Needs food in Texas\nCall [REDACTED]")
        self.assertEqual(row["submission_date"], "2026-11-01")
        self.assertEqual(row["serviced_date"], "")
        self.assertEqual(row["last_updated_at"], "2026-11-03")
        self.assertTrue({
            "req_id", "creator_id", "beneficiary_id", "lead_volunteer_id", "req_doc_link",
            "audio_req_desc", "deletion_reason", "created_loc",
        }.isdisjoint(row))

    def test_handles_plain_csv_and_blanks_invalid_locations(self):
        invalid = ROW.replace("POINT(-97.7431 30.2672)", "POINT(181 37)")
        result = deidentify(f"{HEADER}\n{invalid}\n".encode(), False, self.comprehend, self.places)
        row, = csv.DictReader(io.StringIO(result.decode()))
        self.assertEqual(row["req_loc"], "")
        self.places.reverse_geocode.assert_not_called()

    def process(self, s3, event=None, destination="stakeholder-bucket"):
        process_records(
            [event or record()], s3, "backup-bucket", destination, self.comprehend, self.places,
        )

    def test_rejects_unexpected_inputs_before_writing(self):
        s3 = Mock()
        for event, destination in (
            (record(), "backup-bucket"),
            (record(bucket="another-bucket"), "stakeholder-bucket"),
            (record(key="raw/requests.csv.gz"), "stakeholder-bucket"),
        ):
            with self.subTest(event=event, destination=destination), self.assertRaises(ValueError):
                self.process(s3, event, destination)
        s3.get_object.assert_not_called()

        for data in (f"{HEADER},new_column\n", f"{HEADER}\n{ROW},extra\n", f"{HEADER}\n1,2\n"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                s3.get_object.return_value = {"Body": io.BytesIO(gzip.compress(data.encode()))}
                self.process(s3)
        s3.put_object.assert_not_called()

    def test_existing_copy_survives_changed_provider_result(self):
        data = gzip.compress(f"{HEADER}\n{ROW}\n".encode(), mtime=0)
        s3 = Mock()
        s3.get_object.side_effect = lambda **_: {"Body": io.BytesIO(data)}
        s3.put_object.side_effect = [None, ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")]
        self.process(s3)
        self.places.reverse_geocode.return_value = {"ResultItems": []}
        self.process(s3)
        first, second = (call.kwargs for call in s3.put_object.call_args_list)
        self.assertEqual(first["Key"], second["Key"])
        self.assertNotEqual(first["Body"], second["Body"])
        self.assertEqual(second["IfNoneMatch"], "*")

    def test_upload_permission_failure_is_reported(self):
        s3 = Mock()
        s3.get_object.return_value = {"Body": io.BytesIO(gzip.compress(f"{HEADER}\n{ROW}\n".encode()))}
        s3.put_object.side_effect = ClientError({"Error": {"Code": "AccessDenied"}}, "PutObject")
        with self.assertRaises(ClientError):
            self.process(s3)

    def test_different_source_content_gets_a_different_key(self):
        s3 = Mock()
        for row in (ROW, ROW.replace("Needs food", "Needs more food")):
            s3.get_object.return_value = {"Body": io.BytesIO(gzip.compress(f"{HEADER}\n{row}\n".encode()))}
            self.process(s3)
        first, second = (call.kwargs["Key"] for call in s3.put_object.call_args_list)
        self.assertNotEqual(first, second)

    def test_repeated_values_reuse_provider_results(self):
        data = f"{HEADER}\n{ROW}\n{ROW}\n".encode()
        result = deidentify(data, False, self.comprehend, self.places)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(result.decode())))), 2)
        self.places.reverse_geocode.assert_called_once()
        self.assertEqual(self.comprehend.detect_pii_entities.call_count, 2)


@pytest.mark.parametrize(("text", "expected"), [
    ("Food assistance in Texas", "Food assistance in Texas"),
    ("Family of 5 needs help on Tuesday", "Family of 5 needs help on Tuesday"),
    ("Email ana@example.org for details", "Email [REDACTED] for details"),
    ("Email ana [at] example [dot] org", "Email [REDACTED]"),
    ("Call (512) 555-0100 today", "Call [REDACTED] today"),
    ("Call +1 512-555-0100", "Call [REDACTED]"),
    ("Call +44 20 7946 0958", "Call [REDACTED]"),
    ("Call five one two five five five zero one zero zero", "Call [REDACTED]"),
    ("SSN 123-45-6789", "SSN [REDACTED]"),
    ("DOB: 1990-11-05", "DOB: [REDACTED]"),
    ("Date of birth is March 2, 1980", "Date of birth is [REDACTED]"),
    ("Fecha de nacimiento: 05/11/1990", "Fecha de nacimiento: [REDACTED]"),
    ("Send to 123 Main Street, Apt 4 in Texas", "Send to [REDACTED] in Texas"),
    ("Mail to 123 Main St., Apt 4 in Texas", "Mail to [REDACTED] in Texas"),
    ("Mail to 123 Main St. #42 in Texas", "Mail to [REDACTED] in Texas"),
    ("Mail to 123 Main St., Apt #42 in Texas", "Mail to [REDACTED] in Texas"),
    ("Send to P.O. Box 123", "Send to [REDACTED]"),
    ("Pickup at POINT(-97.7431 30.2672)", "Pickup at [REDACTED]"),
    ("Pickup at 30.2672, -97.7431", "Pickup at [REDACTED]"),
])
def test_local_pii_patterns(text, expected):
    comprehend = Mock()
    comprehend.detect_pii_entities.return_value = {"Entities": []}
    assert mask_text(text, comprehend, set()) == expected


@pytest.mark.parametrize(("text", "entities", "expected", "language"), [
    ("Ana García needs help in Texas", [("Texas", "ADDRESS"), ("Ana García", "NAME")],
     "[REDACTED] needs help in Texas", "en"),
    ("Me llamo Ana García y necesito comida", [("Ana García", "NAME")],
     "Me llamo [REDACTED] y necesito comida", "es"),
    ("Email ana@example.org", [("ana", "NAME"), ("ana@example.org", "EMAIL")],
     "Email [REDACTED]", "en"),
    ("Family of 5 needs help Tuesday", [("5", "AGE"), ("Tuesday", "DATE_TIME")],
     "Family of 5 needs help Tuesday", "en"),
    ("Mail to 123 Main St, Austin, TX 78701", [("123 Main St, Austin, TX 78701", "ADDRESS")],
     "Mail to [REDACTED]", "en"),
    ("Café nearby; ask José García", [("José García", "NAME")],
     "Café nearby; ask [REDACTED]", "en"),
])
def test_comprehend_pii_spans(text, entities, expected, language):
    comprehend = Mock()
    comprehend.detect_pii_entities.return_value = {"Entities": [entity(text, *e) for e in entities]}
    assert mask_text(text, comprehend, {"texas"}) == expected
    comprehend.detect_pii_entities.assert_called_once_with(Text=text, LanguageCode=language)


@pytest.mark.parametrize("text", ["", " \n"])
def test_blank_fields_skip_comprehend(text):
    comprehend = Mock()
    assert mask_text(text, comprehend, set()) == text
    comprehend.detect_pii_entities.assert_not_called()


@pytest.mark.parametrize("offsets", [(-1, 2), (2, 1), (0, 25)])
def test_invalid_pii_offsets_fail_closed(offsets):
    comprehend = Mock()
    start, end = offsets
    comprehend.detect_pii_entities.return_value = {"Entities": [
        {"Type": "NAME", "BeginOffset": start, "EndOffset": end},
    ]}
    with pytest.raises(ValueError, match="Invalid PII offsets"):
        mask_text("Ana", comprehend, set())


@pytest.mark.parametrize("location", ["", "Austin", "POINT EMPTY", "POINT(NaN 30)",
                                      "POINT(-97.7431 91)", "POINT(181 30)"])
def test_invalid_coordinates_are_not_sent_to_geocoder(location):
    places = Mock()
    assert broad_location(location, places) == ("", "")
    places.reverse_geocode.assert_not_called()


@pytest.mark.parametrize(("matches", "expected"), [
    ([{"Address": {"Country": {"Name": "Canada"}, "PostalCode": "M5H 2N2"}}], ("", "Canada")),
    ([{"Address": {"Locality": "Toronto", "Label": "Toronto"}}], ("", "")),
    ([], ("", "")),
])
def test_location_fallback_only_uses_broad_labels(matches, expected):
    places = Mock()
    places.reverse_geocode.return_value = {"ResultItems": matches}
    assert broad_location("POINT(-79.3832 43.6532)", places) == expected
    assert places.reverse_geocode.call_args.kwargs["QueryPosition"] == [-79.3832, 43.6532]


@pytest.mark.parametrize("failing_service", ["comprehend", "places"])
def test_provider_failure_prevents_publication(failing_service):
    s3 = Mock()
    s3.get_object.return_value = {"Body": io.BytesIO(gzip.compress(f"{HEADER}\n{ROW}\n".encode()))}
    comprehend, places = providers()
    failed_call = comprehend.detect_pii_entities if failing_service == "comprehend" else places.reverse_geocode
    failed_call.side_effect = RuntimeError("Service unavailable")
    with pytest.raises(RuntimeError, match="Service unavailable"):
        process_records([record()], s3, "backup-bucket", "stakeholder-bucket", comprehend, places)
    s3.put_object.assert_not_called()
