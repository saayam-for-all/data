"""Tests for stage 2 of the request archive (issue #653).

Run from data-engineering/:  python -m pytest tests/test_requests_s3_deidentify.py
No AWS account needed: Comprehend is the replay client over recorded responses.
"""
import csv
import importlib.util
import io
import os
import re

import pytest

from src.requests_s3_deidentify import deidentify, lambda_function
from src.requests_s3_deidentify.deidentify import (
    DeidentificationError,
    coarsen_point,
    deidentify_csv,
    load_config,
    load_hmac_key,
    pseudonymize,
)
from src.requests_s3_deidentify.replay_comprehend import ReplayComprehend

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "requests_s3_deidentify")
SAMPLE = os.path.join(FIXTURES, "sample_backup_export.csv")
SPANS = os.path.join(FIXTURES, "comprehend_spans.json")
KEY = b"test-key-0123456789abcdef"


def _load_fixture_module(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(FIXTURES, f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def sample_text():
    with open(SAMPLE, encoding="utf-8", newline="") as fh:
        return fh.read()


@pytest.fixture(scope="module")
def sample_rows(sample_text):
    return list(csv.DictReader(io.StringIO(sample_text, newline="")))


@pytest.fixture(scope="module")
def client():
    return ReplayComprehend(SPANS)


@pytest.fixture
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def output(sample_text, client):
    out, stats = deidentify_csv(sample_text, load_config(), KEY, client)
    return out, stats, list(csv.DictReader(io.StringIO(out, newline="")))


# ------------------------------------------------------------------ config
def test_config_lists_every_stage1_column_exactly_once(cfg, sample_rows):
    actions = deidentify.column_actions(cfg)
    assert set(sample_rows[0]) == set(actions)
    total = sum(len(cfg[g]) for g in deidentify._GROUPS)
    assert total == len(actions) == 28


def test_config_rejects_column_in_two_groups(cfg):
    cfg["drop_columns"].append("req_desc")
    with pytest.raises(DeidentificationError, match="req_desc"):
        deidentify.validate_config(cfg)


def test_unknown_column_stops_the_batch(cfg, client):
    text = "req_id,new_free_text\nREQ-1,call me at 480-555-0142\n"
    with pytest.raises(DeidentificationError, match="new_free_text"):
        deidentify_csv(text, cfg, KEY, client)


def test_ragged_row_stops_the_batch(cfg, client):
    text = "req_id,req_status\nREQ-1,CREATED,extra\n"
    with pytest.raises(DeidentificationError, match="field count"):
        deidentify_csv(text, cfg, KEY, client)


def test_missing_or_short_hmac_key_refuses_to_run():
    with pytest.raises(DeidentificationError):
        load_hmac_key({})
    with pytest.raises(DeidentificationError):
        load_hmac_key({"DEID_HMAC_KEY": "short"})
    assert load_hmac_key({"DEID_HMAC_KEY": "x" * 16}) == b"x" * 16


# ------------------------------------------------------------------ columns
def test_dropped_columns_are_gone_and_order_is_kept(output, sample_rows, cfg):
    _, stats, rows = output
    expected = [c for c in sample_rows[0] if c not in cfg["drop_columns"]]
    assert list(rows[0]) == expected
    assert stats["columns_dropped"] == ["req_doc_link", "audio_req_desc"]
    assert len(rows) == len(sample_rows) == stats["rows"] == 144


def test_kept_columns_are_unchanged(output, sample_rows, cfg):
    _, _, rows = output
    for before, after in zip(sample_rows, rows):
        for col in cfg["keep_columns"]:
            assert after[col] == before[col]


def test_user_ids_are_keyed_hashes(output, sample_rows, cfg):
    out, _, rows = output
    assert "SID-" not in out
    for before, after in zip(sample_rows, rows):
        for col in cfg["hash_columns"]:
            if before[col]:
                assert re.fullmatch(r"[0-9a-f]{64}", after[col])
                assert after[col] == pseudonymize(before[col], KEY)
            else:
                assert after[col] == ""


def test_same_user_gets_same_hash_in_every_column():
    a = pseudonymize("SID-00-000-000-000-000-903", KEY)
    assert a == pseudonymize("SID-00-000-000-000-000-903", KEY)
    assert a != pseudonymize("SID-00-000-000-000-000-903", b"another-key-0123456789")


def test_locations_are_coarsened(output, sample_rows):
    _, stats, rows = output
    assert stats["locations_coarsened"] == sum(1 for r in sample_rows if r["req_loc"])
    for before, after in zip(sample_rows, rows):
        if before["req_loc"]:
            assert re.fullmatch(r"POINT\(-?\d+\.\d -?\d+\.\d\)", after["req_loc"])
        else:
            assert after["req_loc"] == ""
    assert rows[0]["req_loc"] == "POINT(-112.1 33.4)"


@pytest.mark.parametrize("value,decimals,expected", [
    ("POINT(-112.0740373 33.4483771)", 1, "POINT(-112.1 33.4)"),
    ("POINT(-112.0740373 33.4483771)", 0, "POINT(-112 33)"),
    ("SRID=4326;POINT(-0.04 51.5)", 1, "POINT(0.0 51.5)"),
    ("point( 2.25 3.35 )", 1, "POINT(2.2 3.4)"),
    ("", 1, ""),
    ("Tempe, AZ", 1, None),
])
def test_coarsen_point(value, decimals, expected):
    assert coarsen_point(value, decimals) == expected


def test_unparseable_location_is_blanked_not_passed_through(cfg, client):
    text = "req_id,req_loc\nREQ-1,742 Evergreen Terrace\n"
    out, stats = deidentify_csv(text, cfg, KEY, client)
    assert "Evergreen" not in out
    assert stats["locations_blanked"] == 1


# ------------------------------------------------------------------ free text
def test_every_labelled_pii_value_is_removed(output, sample_rows):
    """Score against the labelled cases shipped with the zip (all 144 recorded texts)."""
    _, _, rows = output
    labelled = {}
    for mod in (_load_fixture_module("testset"), _load_fixture_module("indep_testset")):
        for text, gold in mod.DEV + mod.HELDOUT:
            labelled[text] = gold
    checked = 0
    for before, after in zip(sample_rows, rows):
        for col in ("req_subj", "req_desc"):
            for pii, _label in labelled.get(before[col], []):
                assert pii not in after[col], f"{pii!r} survived in {col}"
                checked += 1
    assert checked >= 100


def test_phone_gets_placeholder_and_date_time_is_kept(output):
    _, _, rows = output
    assert rows[0]["req_desc"] == (
        "Need a ride to dialysis on Friday. You can reach me at [PHONE] after 5pm."
    )


def test_age_is_kept_by_default(output, sample_rows):
    _, _, rows = output
    idx = next(i for i, r in enumerate(sample_rows) if r["req_desc"].startswith("Need winter coats"))
    assert rows[idx]["req_desc"] == sample_rows[idx]["req_desc"]


def test_ignored_types_come_from_config(cfg, client):
    cfg["ignored_entity_types"] = []
    text = ("req_id,req_desc\nREQ-1,"
            "Need a ride to dialysis on Friday. You can reach me at (480) 555-0142 after 5pm.\n")
    out, _ = deidentify_csv(text, cfg, KEY, client)
    assert "after [DATE_TIME]." in out and "5pm" not in out


def test_label_map_gives_consistent_placeholders(output, sample_rows):
    _, _, rows = output
    out_text = "\n".join(r["req_subj"] + r["req_desc"] for r in rows)
    for raw in ("[SSN]", "[IN_AADHAAR]", "[PASSPORT_NUMBER]", "[CREDIT_DEBIT_NUMBER]"):
        assert raw not in out_text
    assert "[ID]" in out_text and "[CARD]" in out_text


def test_blank_text_is_not_sent_to_comprehend(cfg):
    class Boom:
        def detect_pii_entities(self, **_):
            raise AssertionError("should not be called")

    out, stats = deidentify_csv("req_id,deletion_reason\nREQ-1,\nREQ-2,   \n", cfg, KEY, Boom())
    assert stats["text_values_scrubbed"] == 0


# ------------------------------------------------------------------ fail closed
def test_unscanned_text_fails_instead_of_looking_clean(cfg, client):
    secret = "Unrecorded text: call Jane on 480-555-0199"
    with pytest.raises(DeidentificationError) as exc:
        deidentify_csv(f"req_id,req_desc\nREQ-1,{secret}\n", cfg, KEY, client)
    assert "480-555-0199" not in str(exc.value) and "Jane" not in str(exc.value)


def test_comprehend_outage_fails_instead_of_falling_back(cfg):
    class Throttled(Exception):
        response = {"Error": {"Code": "ThrottlingException"}}

    class Down:
        def detect_pii_entities(self, **_):
            raise Throttled()

    with pytest.raises(DeidentificationError, match="ThrottlingException"):
        deidentify_csv("req_id,req_desc\nREQ-1,hello\n", cfg, KEY, Down())


# ------------------------------------------------------------------ idempotence
def test_rerun_on_same_backup_file_gives_identical_output(sample_text, output):
    out_again, _ = deidentify_csv(sample_text, load_config(), KEY, ReplayComprehend(SPANS))
    assert out_again == output[0]


def test_core_module_does_not_import_boto3():
    src = os.path.join(os.path.dirname(deidentify.__file__), "deidentify.py")
    with open(src, encoding="utf-8") as fh:
        assert not re.search(r"^\s*(import|from)\s+boto3", fh.read(), re.MULTILINE)


# ------------------------------------------------------------------ lambda handler
class FakeS3:
    def __init__(self, objects):
        self.objects = dict(objects)
        self.gets, self.puts = [], []

    def get_object(self, Bucket, Key):
        self.gets.append((Bucket, Key))
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def put_object(self, Bucket, Key, Body, **kwargs):
        self.puts.append((Bucket, Key, kwargs))
        self.objects[(Bucket, Key)] = Body


IN_KEY = "requests/last_updated_year=2026/last_updated_month=09/last_updated_day=01/run_id=7/requests.csv"


@pytest.fixture
def lambda_env(monkeypatch):
    monkeypatch.setenv("BACKUP_BUCKET", "saayam-request-archive")
    monkeypatch.setenv("STAKEHOLDER_BUCKET", "saayam-request-stakeholder")
    monkeypatch.setenv("DEID_HMAC_KEY", KEY.decode())
    monkeypatch.delenv("INPUT_PREFIX", raising=False)
    monkeypatch.delenv("OUTPUT_PREFIX", raising=False)


def _s3_event(bucket, key):
    return {"Records": [{"s3": {"bucket": {"name": bucket}, "object": {"key": key}}}]}


def test_handler_reads_backup_and_writes_only_to_stakeholder(lambda_env, sample_text, client, output):
    s3 = FakeS3({("saayam-request-archive", IN_KEY): sample_text.encode()})
    resp = lambda_function.lambda_handler(
        _s3_event("saayam-request-archive", IN_KEY.replace("=", "%3D")), None, s3=s3, comprehend=client)
    assert resp["statusCode"] == 200
    assert s3.gets == [("saayam-request-archive", IN_KEY)]
    assert [(b, k) for b, k, _ in s3.puts] == [("saayam-request-stakeholder", IN_KEY)]
    _, _, kwargs = s3.puts[0]
    assert "Metadata" not in kwargs and "Tagging" not in kwargs
    assert s3.objects[("saayam-request-stakeholder", IN_KEY)].decode() == output[0]


def test_handler_refuses_other_buckets(lambda_env, client):
    s3 = FakeS3({})
    with pytest.raises(lambda_function.DeidentificationError, match="only the backup bucket"):
        lambda_function.lambda_handler({"bucket": "someone-else", "key": IN_KEY}, None, s3=s3, comprehend=client)
    assert s3.gets == [] and s3.puts == []


def test_handler_refuses_same_bucket_for_input_and_output(lambda_env, monkeypatch, client):
    monkeypatch.setenv("STAKEHOLDER_BUCKET", "saayam-request-archive")
    with pytest.raises(lambda_function.DeidentificationError, match="must not be the backup bucket"):
        lambda_function.lambda_handler({"bucket": "saayam-request-archive", "key": IN_KEY}, None,
                                       s3=FakeS3({}), comprehend=client)


def test_handler_writes_nothing_when_a_row_fails(lambda_env, client):
    bad = "req_id,req_desc\nREQ-1,Unrecorded text with 480-555-0199\n"
    s3 = FakeS3({("saayam-request-archive", IN_KEY): bad.encode()})
    with pytest.raises(lambda_function.DeidentificationError):
        lambda_function.lambda_handler({"bucket": "saayam-request-archive", "key": IN_KEY}, None,
                                       s3=s3, comprehend=client)
    assert s3.puts == []


def test_output_key_respects_prefixes():
    assert lambda_function.output_key("requests/a/b.csv", "requests/", "deidentified/") == "deidentified/a/b.csv"
    with pytest.raises(lambda_function.DeidentificationError):
        lambda_function.output_key("other/a.csv", "requests/", "requests/")
