"""Offline stage 2 tests. Set PII_KIT_DIR to include the maintainer's full replay."""

import ast
import csv
import gzip
import io
import os
import unittest
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import quote_plus

from src.requests_deidentify.lambda_function import process_event
from src.requests_deidentify.replay_comprehend import NotRecorded, ReplayComprehend
from src.requests_deidentify.transform import POLICY, coarse_point, scrub, transform

SOURCE, TARGET = "private-backup", "stakeholder-archive"
KEY = "backup/requests/ingest_date=2026-11-17/requests_20000101T000000_20261117T120000.csv"
HEADER = [
    "req_id",
    "creator_id",
    "req_for_id",
    "req_for",
    "req_islead_id",
    "req_islead",
    "req_cat_id",
    "req_cat_name",
    "req_type_id",
    "req_type",
    "req_priority_id",
    "req_priority",
    "req_status_id",
    "req_status",
    "req_loc",
    "iscalamity",
    "req_subj",
    "req_desc",
    "req_doc_link",
    "audio_req_desc",
    "submission_date",
    "serviced_date",
    "last_updated_at",
    "to_public",
    "beneficiary_id",
    "lead_volunteer_id",
    "deletion_reason",
    "created_loc",
]
DROP = {
    "req_id",
    "creator_id",
    "beneficiary_id",
    "lead_volunteer_id",
    "req_doc_link",
    "audio_req_desc",
    "created_loc",
}


def backup(*rows, header=HEADER):
    """Build an independent stage 1 fixture."""
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, header)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def event(key=KEY, bucket=SOURCE):
    """Encode the key as S3 does for an object-created event."""
    return {
        "Records": [
            {
                "eventSource": "aws:s3",
                "eventName": "ObjectCreated:Put",
                "s3": {"bucket": {"name": bucket}, "object": {"key": quote_plus(key)}},
            }
        ]
    }


class Store:
    """Expose just the two S3 operations needed by this stage."""

    def __init__(self, data):
        self.data, self.calls, self.outputs = data, [], []

    def get_object(self, *, Bucket, Key):
        self.calls.append(("read", Bucket, Key))
        return {"Body": io.BytesIO(self.data)}

    def put_object(self, *, Bucket, Key, Body, **kwargs):
        self.calls.append(("write", Bucket, Key))
        self.outputs.append(Body.read())


def decode(data):
    """Decode actual stakeholder bytes for assertions."""
    return list(csv.DictReader(io.StringIO(gzip.decompress(data).decode(), newline="")))


class StageTwo(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.detect_pii_entities.return_value = {"Entities": []}

    def test_projection_and_redaction(self):
        row = dict.fromkeys(DROP, "never-publish")
        row.update(
            req_subj="Email me at person@example.org",
            req_desc="Call 480-555-0187",
            deletion_reason='Moved,\n"see SID-00-123 and s3://private-backup/file"',
            req_loc="POINT(-74.006 40.7128)",
            req_status="RESOLVED",
            submission_date="2026-09-01 12:45:08.123",
        )
        store = Store(backup(row))
        self.assertEqual(
            process_event(event(), store, self.client, SOURCE, TARGET), {"files": 1, "rows": 1}
        )
        self.assertEqual(
            store.calls,
            [("read", SOURCE, KEY), ("write", TARGET, KEY.removeprefix("backup/") + ".gz")],
        )
        (result,) = decode(store.outputs[0])
        self.assertEqual(set(result), set(HEADER) - DROP)
        self.assertNotIn("never-publish", str(result))
        self.assertEqual(result["req_subj"], "Email me at [EMAIL]")
        self.assertEqual(result["req_desc"], "Call [PHONE]")
        self.assertEqual(result["deletion_reason"], 'Moved,\n"see [ID] and [URL]')
        self.assertEqual(result["submission_date"], "2026-09-01")
        self.assertEqual(result["req_status"], "RESOLVED")
        self.assertEqual(result["req_loc"], "POINT(-74.5 40.5)")
        self.assertEqual(self.client.detect_pii_entities.call_count, 3)

    def test_policy_filters_before_merge(self):
        self.client.detect_pii_entities.return_value = {
            "Entities": [
                {"BeginOffset": 0, "EndOffset": 3, "Type": "NAME", "Score": None},
                {"BeginOffset": 0, "EndOffset": 10, "Type": "DATE_TIME"},
                {"BeginOffset": 11, "EndOffset": 13, "Type": "AGE"},
            ]
        }
        value = "Ana Friday 31"
        self.assertEqual(scrub(value, self.client, POLICY["ignore_entities"]), "[NAME] Friday 31")
        self.assertEqual(scrub(value, self.client, []), "[NAME] [AGE]")

    def test_local_rules_survive_ignored_remote_type(self):
        self.client.detect_pii_entities.return_value = {
            "Entities": [{"BeginOffset": 4, "EndOffset": 14, "Type": "DATE_TIME"}]
        }
        self.assertEqual(scrub("DOB 02/03/1990", self.client, ["DATE_TIME"]), "DOB [DOB]")

    def test_grid_and_invalid_points(self):
        self.assertEqual(coarse_point("POINT(180 -90)"), "POINT(179.5 -89.5)")
        for bad in ("", "not a location", "POINT(0 91)", "POINT(181 0)", "POINT(nan 1)"):
            self.assertEqual(coarse_point(bad), "")

    def test_bucket_and_event_boundary(self):
        for notification, dest in (
            (event(), SOURCE),
            (event(bucket=TARGET), TARGET),
            (event("raw/requests.csv"), TARGET),
            (event(KEY.replace("requests_2", "../2")), TARGET),
        ):
            store = Store(b"")
            with self.assertRaises(ValueError):
                process_event(notification, store, self.client, SOURCE, dest)
            self.assertFalse(store.calls)

    def test_schema_drift_and_bad_rows_fail_closed(self):
        for data in (
            backup(header=HEADER + ["new_detail"]),
            backup(header=HEADER[:-1]),
            backup(header=HEADER[:-1] + ["req_id"]),
            backup({}) + b"short,row\n",
            backup({"submission_date": "invalid"}),
            b"",
            backup() + b'"unclosed',
        ):
            store = Store(data)
            with self.assertRaises((ValueError, csv.Error)):
                process_event(event(), store, self.client, SOURCE, TARGET)
            self.assertFalse(store.outputs)

    def test_failed_or_malformed_second_scan_never_publishes(self):
        for failure in (
            NotRecorded(),
            TimeoutError(),
            {},
            {"Entities": None},
            {"Entities": [{"BeginOffset": -1, "EndOffset": 1, "Type": "NAME"}]},
        ):
            self.client.detect_pii_entities.side_effect = [{"Entities": []}, failure]
            store = Store(backup({"req_desc": "ok"}, {"req_desc": "unscanned"}))
            with self.assertRaises((KeyError, TimeoutError, ValueError, TypeError)):
                process_event(event(), store, self.client, SOURCE, TARGET)
            self.assertFalse(store.outputs)

    def test_cannot_publish_truncated_gzip(self):
        store = Store(gzip.compress(backup({}))[:-4])
        with self.assertRaises(EOFError):
            process_event(event(KEY + ".gz"), store, self.client, SOURCE, TARGET)
        self.assertFalse(store.outputs)

    def test_oversized_text_never_gets_a_partial_scan(self):
        store = Store(backup({"req_desc": "x" * 20_001}))
        with self.assertRaises(ValueError):
            process_event(event(), store, self.client, SOURCE, TARGET)
        self.client.detect_pii_entities.assert_not_called()
        self.assertFalse(store.outputs)

    def test_text_list_is_configurable(self):
        policy = dict(
            POLICY, text=["req_desc"], drop=POLICY["drop"] + ["req_subj", "deletion_reason"]
        )
        out = io.StringIO()
        transform(io.StringIO(backup({"req_subj": "omitted"}).decode()), out, self.client, policy)
        self.assertNotIn("req_subj", out.getvalue())
        self.assertNotIn("omitted", out.getvalue())

    def test_replay_is_byte_stable_for_plain_and_gzip(self):
        data = backup({"req_desc": "Hello"}, {"req_desc": "world"})
        store = Store(data)
        process_event(event(), store, self.client, SOURCE, TARGET)
        store.data = gzip.compress(data)
        process_event(event(KEY + ".gz"), store, self.client, SOURCE, TARGET)
        self.assertEqual(store.outputs[0], store.outputs[1])
        self.assertEqual([r["req_desc"] for r in decode(store.outputs[0])], ["Hello", "world"])

    @unittest.skipUnless(os.getenv("PII_KIT_DIR"), "issue #653 replay kit not supplied")
    def test_provided_backup(self):
        kit = Path(os.environ["PII_KIT_DIR"])
        client = ReplayComprehend(kit / "comprehend_spans.json")
        raw = (kit / "sample_backup_export.csv").read_bytes()
        store = Store(gzip.compress(raw))
        for _ in range(2):
            result = process_event(event(KEY + ".gz"), store, client, SOURCE, TARGET)
            self.assertEqual(result, {"files": 1, "rows": 144})
        self.assertEqual(store.outputs[0], store.outputs[1])
        rows = decode(store.outputs[0])
        self.assertEqual(len(rows), 144)
        self.assertEqual(set(rows[0]), set(HEADER) - DROP)
        self.assertIn("[PHONE]", rows[0]["req_desc"])
        self.assertNotIn("SID-", str(rows))
        self.assertNotIn("REQ-", str(rows))
        # Read the kit's literal labels without executing downloaded Python.
        labels = {}
        for name in ("testset.py", "indep_testset.py"):
            module = ast.parse((kit / name).read_text(encoding="utf-8"))
            for node in module.body:
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.List):
                    labels.update(ast.literal_eval(node.value))
        originals = list(csv.DictReader(io.StringIO(raw.decode(), newline="")))
        for column in ("req_subj", "req_desc"):
            self.assertEqual({r[column] for r in originals}, set(labels))
            for original, published in zip(originals, rows):
                for sensitive, _ in labels[original[column]]:
                    self.assertNotIn(sensitive.casefold(), published[column].casefold())
        with self.assertRaises(NotRecorded):
            scrub("outside the recording", client, [])
