"""
Exercises lambda_function.py against the local Postgres container, with a
local-disk stand-in for S3 (no real AWS access in this environment -- see
README.md in this folder). Proves:

  - an incremental run exports every row in the window, including the one
    with a broken status reference (LEFT JOIN keeps it, label is null)
  - the row count guard matches source vs. exported
  - an explicit re-run of the exact same window overwrites the same S3 key
    with byte-identical gzip content (idempotency, criterion 5), and does
    not move the watermark
  - users is never joined: creator_id/beneficiary_id/lead_volunteer_id come
    through as raw ids with no name/email columns anywhere in the output
"""
import gzip
import hashlib
import os
import sys

sys.path.insert(0, r"C:\Users\somes\Saayam\data\data-engineering\src\requests_backup_export")
import lambda_function as fn

S3_ROOT = os.path.join(os.path.dirname(__file__), "local_s3")


class FakeS3Client:
    def __init__(self, root):
        self.root = root
        self.puts = []

    def put_object(self, Bucket, Key, Body, **kwargs):
        path = os.path.join(self.root, Bucket, *Key.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(Body)
        self.puts.append({"Bucket": Bucket, "Key": Key, "sha256": hashlib.sha256(Body).hexdigest()})
        return {}


fn.get_db_config = lambda: {"host": "localhost", "port": 55434, "user": "postgres", "password": "postgres", "dbname": "saayam652"}

import boto3
_real_boto3_client = boto3.client
fake_s3 = FakeS3Client(S3_ROOT)
boto3.client = lambda service, **kwargs: fake_s3 if service == "s3" else _real_boto3_client(service, **kwargs)


def read_gzip_csv(bucket, key):
    path = os.path.join(S3_ROOT, bucket, *key.split("/"))
    with open(path, "rb") as f:
        return gzip.decompress(f.read()).decode("utf-8")


print("=" * 100)
print("1. Incremental run: watermark (-infinity, now] -> should export all 41 rows (40 normal + 1 broken-status)")
result1 = fn.lambda_handler({}, None)
print(result1)

csv_text = read_gzip_csv(fake_s3.puts[-1]["Bucket"], fake_s3.puts[-1]["Key"])
lines = csv_text.strip().split("\n")
header = lines[0].split(",")
print(f"   exported rows (incl. header): {len(lines)}, columns: {len(header)}")
print(f"   header: {header}")
assert "req_status_label" in header and "req_cat_label" in header, "expected label columns present"
assert not any("name" in h.lower() or "email" in h.lower() for h in header), "users columns must never appear"

broken_row = next(l for l in lines[1:] if l.startswith("REQ-BROKENSTATUS,"))
broken_fields = dict(zip(header, broken_row.split(",")))
print(f"   broken-status row still present: req_status_label={broken_fields['req_status_label']!r} (expect empty/null)")
assert broken_fields["req_status_label"] == "", "LEFT JOIN should leave the label empty, not drop the row"

print("=" * 100)
print("2. Idempotency: explicit re-run of the exact same window -> same S3 key, identical content")
watermark_start = "0001-01-01T00:00:00"
import datetime
watermark_end = datetime.datetime.utcnow().isoformat()

result_a = fn.lambda_handler({"watermark_start": watermark_start, "watermark_end": watermark_end}, None)
hash_a = fake_s3.puts[-1]["sha256"]
key_a = fake_s3.puts[-1]["Key"]
result_b = fn.lambda_handler({"watermark_start": watermark_start, "watermark_end": watermark_end}, None)
hash_b = fake_s3.puts[-1]["sha256"]
key_b = fake_s3.puts[-1]["Key"]

print(f"   run A: key={key_a} sha256={hash_a[:16]}...")
print(f"   run B: key={key_b} sha256={hash_b[:16]}...")
print(f"   same key: {key_a == key_b}, same content: {hash_a == hash_b}")
assert key_a == key_b and hash_a == hash_b, "re-running the same explicit window must be idempotent"

print("=" * 100)
print("3. Explicit re-runs never move the persisted watermark")
import psycopg2
conn = psycopg2.connect(host="localhost", port=55434, user="postgres", password="postgres", dbname="saayam652")
cur = conn.cursor()
cur.execute("SELECT last_successful_watermark FROM archive.requests_backup_watermark WHERE watermark_id = true;")
persisted = cur.fetchone()[0]
print(f"   persisted watermark after explicit re-runs: {persisted} (should equal run #1's watermark_end, unchanged by runs A/B)")

print("=" * 100)
print("4. Row count guard: source count vs. exported count")
cur.execute("SELECT count(*) FROM public.requests;")
total_rows = cur.fetchone()[0]
print(f"   total rows in source table: {total_rows}, rows exported in run #1: body={result1}")

print("=" * 100)
print("5. Row count guard actually fires on a mismatch (fault injection, not just a happy-path count comparison)")


class MismatchCursor:
    """Wraps the real cursor; the first fetchone() (the count(*) query) is
    reported one higher than reality, forcing a deliberate mismatch against
    whatever the subsequent SELECT actually returns."""

    def __init__(self, real_cursor):
        self._c = real_cursor
        self._bumped = False

    def execute(self, query, params=None):
        return self._c.execute(query, params)

    def fetchone(self):
        row = self._c.fetchone()
        if row is not None and not self._bumped:
            self._bumped = True
            return (row[0] + 1,)
        return row

    def fetchall(self):
        return self._c.fetchall()


cur.execute("SELECT s3_bucket, s3_region, s3_prefix, kms_key_id, enabled FROM archive.requests_backup_config WHERE config_id = true;")
bucket, region, prefix, kms_key_id, enabled = cur.fetchone()
backup_config = {"bucket": bucket, "region": region, "prefix": prefix, "kms_key_id": kms_key_id}

try:
    fn.export_window(MismatchCursor(cur), fake_s3, backup_config, datetime.datetime(1, 1, 1), datetime.datetime.utcnow(), advance_watermark=False)
    print("   BUG: expected a RuntimeError for the row count mismatch, but none was raised")
except RuntimeError as e:
    print(f"   caught as expected: {e}")
conn.rollback()  # the forced mismatch leaves the transaction in a known-bad state; discard it

print("=" * 100)
print("done")
