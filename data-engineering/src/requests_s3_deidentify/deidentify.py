"""Stage 2 of the request archive (issue #653): de-identify a stage 1 backup CSV.

Reads the CSV that stage 1 writes to the backup bucket and returns a copy that is
safe for stakeholders:

  * user id columns     -> keyed HMAC-SHA-256 (same id gives the same hash in every column)
  * location columns    -> POINT(lon lat) rounded to `location_decimals`
  * free text columns   -> PII replaced with placeholders such as [PHONE] or [NAME]
  * drop columns        -> removed from the output
  * keep columns        -> copied as is

Every input column must be listed in exactly one of those groups in config.json. A
column that is not listed stops the batch, so a schema change can never leak a new
field into the stakeholder bucket.

No AWS imports here. The Comprehend client is passed in (replay locally, boto3 live),
which keeps this module testable without an AWS account.

Run locally against the sample export:

    PII_SPANS_FILE=tests/fixtures/requests_s3_deidentify/comprehend_spans.json \
    DEID_HMAC_KEY=local-dev-key-not-secret \
    python3 src/requests_s3_deidentify/deidentify.py \
        tests/fixtures/requests_s3_deidentify/sample_backup_export.csv /tmp/deidentified.csv
"""
import csv
import hashlib
import hmac
import io
import json
import logging
import os
import re
from decimal import ROUND_HALF_EVEN, Decimal

try:  # package import (tests) or flat import (Lambda zip / running the file directly)
    from . import comprehend_pii as _cp
except ImportError:
    import comprehend_pii as _cp

log = logging.getLogger(__name__)

_D = _cp._D  # detectors.py: merge(), redact(), detect_layered()
_HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG_PATH = os.path.join(_HERE, "config.json")

_GROUPS = ("keep_columns", "hash_columns", "coarsen_location_columns", "text_columns", "drop_columns")
_MIN_KEY_LEN = 16


class DeidentificationError(Exception):
    """Raised when a batch cannot be de-identified safely. Nothing should be written."""


# ------------------------------------------------------------------ config
def load_config(path=None):
    with open(path or DEFAULT_CONFIG_PATH, encoding="utf-8") as fh:
        cfg = json.load(fh)
    validate_config(cfg)
    return cfg


def validate_config(cfg):
    seen = {}
    for group in _GROUPS:
        for col in cfg.get(group, []):
            if col in seen:
                raise DeidentificationError(f"column {col!r} is in both {seen[col]} and {group}")
            seen[col] = group
    decimals = cfg.get("location_decimals", 1)
    if not isinstance(decimals, int) or isinstance(decimals, bool) or decimals < 0:
        raise DeidentificationError("location_decimals must be a non-negative integer")


def column_actions(cfg):
    return {col: group for group in _GROUPS for col in cfg.get(group, [])}


def load_hmac_key(env=None):
    """The HMAC key comes from the environment (populated from Secrets Manager at deploy).

    It must never be in code or config. Without it the job refuses to run rather than
    writing unkeyed hashes, which could be reversed by hashing the known id format.
    """
    env = os.environ if env is None else env
    key = env.get("DEID_HMAC_KEY", "")
    if len(key) < _MIN_KEY_LEN:
        raise DeidentificationError(f"DEID_HMAC_KEY is missing or shorter than {_MIN_KEY_LEN} characters")
    return key.encode("utf-8")


# ------------------------------------------------------------------ ids and locations
def pseudonymize(value, key):
    if value == "":
        return ""
    return hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()


_POINT = re.compile(
    r"^\s*(?:SRID=\d+;)?POINT\s*\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\)\s*$", re.IGNORECASE
)


def _round(number, decimals):
    q = Decimal(number).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_EVEN)
    if q == 0:
        q = abs(q)  # avoid "-0.0"
    return format(q, "f")


def coarsen_point(value, decimals):
    """'POINT(-112.0740373 33.4483771)' -> 'POINT(-112.1 33.4)' at 1 decimal (about 11 km).

    Returns "" for an empty value and None when the value is not a POINT we understand,
    so the caller can blank it instead of passing an exact location through.
    """
    if not value.strip():
        return ""
    m = _POINT.match(value)
    if not m:
        return None
    lon, lat = (_round(x, decimals) for x in m.groups())
    return f"POINT({lon} {lat})"


# ------------------------------------------------------------------ free text
class _GuardedComprehend:
    """Wraps the Comprehend client passed to detect_patterns_comprehend().

    * drops ignored entity types (e.g. DATE_TIME) before spans are merged, so an ignored
      span can't swallow a neighbouring one in merge()
    * renames types per entity_label_map so placeholders stay consistent ([ID], [CARD])
    * remembers any exception. detect_patterns_comprehend() falls back to regex only when
      Comprehend fails; for this job that would silently publish weaker scrubbing and make
      the output depend on whether a call happened to fail, so the caller fails the batch.
    """

    def __init__(self, client, ignored, label_map):
        self._client = client
        self._ignored = ignored
        self._label_map = label_map
        self.error = None

    def detect_pii_entities(self, Text, LanguageCode="en"):
        try:
            resp = self._client.detect_pii_entities(Text=Text, LanguageCode=LanguageCode)
        except Exception as exc:  # noqa: BLE001 - recorded, then re-raised to the library
            self.error = exc
            raise
        entities = []
        for ent in resp.get("Entities", []):
            if ent["Type"] in self._ignored:
                continue
            entities.append(dict(ent, Type=self._label_map.get(ent["Type"], ent["Type"])))
        return {"Entities": entities}


class TextScrubber:
    def __init__(self, client, cfg):
        self._ignored = frozenset(cfg.get("ignored_entity_types", []))
        self._client = _GuardedComprehend(client, self._ignored, cfg.get("entity_label_map", {}))
        self._layered = bool(cfg.get("use_layered_detectors", True))
        self._cache = {}  # req_subj often repeats req_desc; one Comprehend call per distinct text

    def scrub(self, text):
        if not text or not text.strip():
            return text
        if text in self._cache:
            return self._cache[text]
        self._client.error = None
        spans = _cp.detect_patterns_comprehend(text, self._client)
        err = self._client.error
        if err is not None:
            # No text in the message: it would end up in logs next to the backup data.
            raise DeidentificationError(
                f"Comprehend call failed ({_cp._error_code(err)}); batch stopped, nothing written"
            ) from None
        if self._layered:
            # spoken digits, "name at gmail dot com", address rules, name cue phrases
            spans = spans + [s for s in _D.detect_layered(text) if s[2] not in self._ignored]
        result = _D.redact(text, _D.merge(spans))
        self._cache[text] = result
        return result


# ------------------------------------------------------------------ whole file
def deidentify_csv(csv_text, cfg, key, client):
    """De-identify one stage 1 CSV. Returns (output_csv_text, stats).

    Raises DeidentificationError before anything is returned if the file can't be handled
    safely, so the caller never writes a partial file.
    """
    validate_config(cfg)
    actions = column_actions(cfg)
    reader = csv.DictReader(io.StringIO(csv_text, newline=""))
    header = reader.fieldnames
    if not header:
        raise DeidentificationError("input has no header row")
    unknown = [c for c in header if c not in actions]
    if unknown:
        raise DeidentificationError(f"columns not in config, review them for PII first: {unknown}")
    dupes = sorted({c for c in header if header.count(c) > 1})
    if dupes:
        raise DeidentificationError(f"duplicate columns in input: {dupes}")

    out_cols = [c for c in header if actions[c] != "drop_columns"]
    decimals = cfg.get("location_decimals", 1)
    scrubber = TextScrubber(client, cfg)
    stats = {"rows": 0, "ids_hashed": 0, "locations_coarsened": 0, "locations_blanked": 0,
             "text_values_scrubbed": 0, "text_values_changed": 0,
             "columns_dropped": [c for c in header if actions[c] == "drop_columns"]}

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=out_cols, lineterminator="\n")
    writer.writeheader()
    for line_no, row in enumerate(reader, start=2):
        if None in row or any(v is None for v in row.values()):
            raise DeidentificationError(f"line {line_no}: field count does not match the header")
        out = {}
        for col in out_cols:
            value, action = row[col], actions[col]
            if action == "hash_columns":
                out[col] = pseudonymize(value, key)
                stats["ids_hashed"] += value != ""
            elif action == "coarsen_location_columns":
                coarse = coarsen_point(value, decimals)
                if coarse is None:
                    log.warning("line %d: unparseable %s blanked", line_no, col)
                    stats["locations_blanked"] += 1
                    coarse = ""
                stats["locations_coarsened"] += coarse != ""
                out[col] = coarse
            elif action == "text_columns":
                scrubbed = scrubber.scrub(value)
                stats["text_values_scrubbed"] += bool(value.strip())
                stats["text_values_changed"] += scrubbed != value
                out[col] = scrubbed
            else:
                out[col] = value
        writer.writerow(out)
        stats["rows"] += 1
    return buf.getvalue(), stats


def _main(argv):
    import sys

    if len(argv) != 3:
        sys.exit("usage: deidentify.py INPUT.csv OUTPUT.csv  (needs DEID_HMAC_KEY; PII_SPANS_FILE for replay)")
    try:
        from . import replay_comprehend as rc
    except ImportError:
        import replay_comprehend as rc
    logging.basicConfig(level=logging.INFO)
    with open(argv[1], encoding="utf-8", newline="") as fh:
        text = fh.read()
    out, stats = deidentify_csv(text, load_config(os.environ.get("DEID_CONFIG_PATH")),
                                load_hmac_key(), rc.build())
    with open(argv[2], "w", encoding="utf-8", newline="") as fh:
        fh.write(out)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    import sys

    _main(sys.argv)
