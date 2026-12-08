"""
Stage 2 de-identification of the requests backup (#653).

Pure transformation: CSV text in, CSV text out. No boto3, no database, no file
or network access other than whatever the injected Comprehend client does.
The column rules come from config.json; see COLUMNS.md.

Notes:

  * Deterministic. Same input, config and salt give byte-identical output, so
    a re-run overwrites the stakeholder object with the same bytes.

  * Ignored Comprehend entity types are removed from the client's response,
    before detect_patterns_comprehend() merges spans. Filtering after the merge
    is not safe: merge() keeps one label for overlapping spans, so a date of
    birth found as both DOB and DATE_TIME comes out labelled DATE_TIME and
    would be let through.

  * Error messages name the column and row number, never the value.
"""

import csv
import hashlib
import io
import re
from decimal import ROUND_HALF_UP, Decimal

import comprehend_pii

ACTIONS = ("drop", "hash", "scrub", "coarsen")
POINT = re.compile(r"^POINT\((\S+) (\S+)\)$")


class IgnoreEntityTypes:
    """Comprehend client wrapper that drops the given entity types from each response."""

    def __init__(self, client, ignored: list[str]):
        self._client = client
        self._ignored = set(ignored)

    def detect_pii_entities(self, Text: str, LanguageCode: str = "en") -> dict:
        """Call the wrapped client and remove entities whose Type is ignored."""
        resp = self._client.detect_pii_entities(Text=Text, LanguageCode=LanguageCode)
        kept = [e for e in resp.get("Entities", []) if e["Type"] not in self._ignored]
        return {**resp, "Entities": kept}


def hash_value(value: str, salt: str) -> str:
    """sha256(value || salt) as lowercase hex. Empty stays empty."""
    if value == "":
        return ""
    return hashlib.sha256((value + salt).encode("utf-8")).hexdigest()


def coarsen_point(value: str, decimals: int) -> str:
    """Round both coordinates of POINT(lon lat) half-up. Empty stays empty."""
    if value == "":
        return ""
    m = POINT.match(value)
    if not m:
        raise ValueError("not in POINT(lon lat) format")
    step = Decimal(1).scaleb(-decimals)
    lon, lat = (Decimal(n).quantize(step, rounding=ROUND_HALF_UP) for n in m.groups())
    return f"POINT({lon} {lat})"


def scrub_text(value: str, client) -> str:
    """Replace detected PII spans with [TYPE]. Blank text is returned unchanged."""
    if not value.strip():
        return value
    spans = comprehend_pii.detect_patterns_comprehend(value, client)
    return comprehend_pii._D.redact(value, spans)


def validate_config(config: dict, header: list[str]) -> dict:
    """Return the column rules, raising if an action or column name is unknown."""
    rules = config.get("columns") or {}
    for col, action in rules.items():
        if action not in ACTIONS:
            raise ValueError(f"{col}: unknown action {action!r}")
        if col not in header:
            raise ValueError(f"{col}: in config but not in the CSV header")
    return rules


def deidentify_csv(csv_text: str, config: dict, client, salt: str) -> str:
    """Apply the config's column rules to a stage 1 backup CSV and return the result.

    Columns not named in config["columns"] are copied unchanged. Dropped
    columns are left out; the remaining columns keep their original order.
    """
    if not salt:
        raise ValueError("salt is empty. Set HASH_SALT; IDs cannot be hashed without it.")

    reader = csv.reader(io.StringIO(csv_text, newline=""))
    header = next(reader)
    rules = validate_config(config, header)
    decimals = int(config.get("coarsen_decimals", 1))
    detector_client = IgnoreEntityTypes(client, config.get("ignored_entity_types") or [])

    keep_idx = [i for i, c in enumerate(header) if rules.get(c) != "drop"]
    out = io.StringIO()
    w = csv.writer(out, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    w.writerow([header[i] for i in keep_idx])

    for row_num, row in enumerate(reader, start=2):
        if len(row) != len(header):
            raise ValueError(f"row {row_num}: {len(row)} fields, header has {len(header)}")
        new = []
        for i in keep_idx:
            action, value = rules.get(header[i]), row[i]
            if action == "hash":
                value = hash_value(value, salt)
            elif action == "scrub":
                value = scrub_text(value, detector_client)
            elif action == "coarsen":
                try:
                    value = coarsen_point(value, decimals)
                except (ValueError, ArithmeticError):
                    raise ValueError(f"row {row_num}, {header[i]}: not in POINT(lon lat) format") from None
            new.append(value)
        w.writerow(new)
    return out.getvalue()
