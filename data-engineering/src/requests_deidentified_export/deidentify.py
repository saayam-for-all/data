"""De-identify one stage 1 requests export (issue #653).

CSV text in, CSV text out. Nothing here talks to S3, a database or AWS; the
Comprehend client is passed in. Column rules come from config.json.

The rule throughout is to stop rather than guess. An unknown column, a value
in an unexpected format or a failed scan raises, so nothing is published.
Errors name the row and column but never the value, which may be personal data.
"""
import csv
import io
import math
import re
import struct
from datetime import date
from functools import lru_cache

import detectors
from comprehend_pii import comprehend_spans

ACTIONS = {"keep", "drop", "scrub", "date", "location"}

# Added to the Task 5 detectors. Dates of birth need their own rule because
# Comprehend reports them as DATE_TIME, which the config ignores.
_MONTH_DAY_YEAR = r"[a-z]{3,}\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}"
_DAY_MONTH_YEAR = r"\d{1,2}(?:st|nd|rd|th)?\s+(?:de\s+)?[a-z]{3,}\.?,?\s+(?:de\s+)?\d{4}"
EXTRA_PATTERNS = (
    ("DOB", re.compile(
        r"\b(?:dob|d\.o\.b\.?|date of birth|birth\s?date|birthday|born|fecha de nacimiento|nac[ií])"
        r"\s*(?:(?:is|on|es|el|:|=|-)\s*){0,2}"
        r"(?P<pii>\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}"
        rf"|{_MONTH_DAY_YEAR}|{_DAY_MONTH_YEAR})(?!\d)", re.I)),
    ("ID", re.compile(r"\b(?P<pii>(?:REQ|SID)-\d+(?:-\d+)*)\b", re.I)),
    ("URL", re.compile(r"\b(?P<pii>(?:https?|s3)://\S*[^\s.,;:!?)\]}'\"])", re.I)),
    ("LOCATION", re.compile(
        r"(?P<pii>\bPOINT\s*\([^)]*\)|(?<![\w.])-?\d{1,3}\.\d{3,}\s*,\s*-?\d{1,3}\.\d{3,}(?![\d.]))", re.I)),
)

_NUMBER = r"[+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?"
_WKT_POINT = re.compile(rf"(?:SRID=4326;)?POINT\s*\(\s*({_NUMBER})\s+({_NUMBER})\s*\)", re.I)
_WKT_EMPTY = re.compile(r"(?:SRID=4326;)?POINT\s+EMPTY", re.I)
_TIMESTAMP = re.compile(r"(\d{4}-\d{2}-\d{2})(?:[T ]\d{2}:\d{2}.*)?")
_EWKB_SRID_FLAG = 0x20000000


class DeidentifyError(ValueError):
    """The export cannot be de-identified safely, so nothing may be published."""


def parse_point(value):
    """Return (lon, lat) from WKT or hex EWKB, or None for an empty point.

    Stage 1 writes WKT (`POINT(lon lat)`) today; PR #769 proposes hex EWKB.
    """
    if _WKT_EMPTY.fullmatch(value):
        return None
    match = _WKT_POINT.fullmatch(value)
    if match:
        lon, lat = (float(number) for number in match.groups())
    else:
        lon, lat = _parse_ewkb(value)
        if math.isnan(lon) and math.isnan(lat):     # PostGIS encodes POINT EMPTY this way
            return None
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError("coordinates out of range")
    return lon, lat


def _parse_ewkb(value):
    """Read a 2D point, with or without an SRID, from hex EWKB."""
    try:
        raw = bytes.fromhex(value)
        order = {0: ">", 1: "<"}[raw[0]]
        (kind,) = struct.unpack_from(order + "I", raw, 1)
        offset = 5
        if kind & _EWKB_SRID_FLAG:
            (srid,) = struct.unpack_from(order + "I", raw, offset)
            offset += 4
            if srid != 4326:
                raise ValueError
        if kind & ~_EWKB_SRID_FLAG != 1 or len(raw) != offset + 16:
            raise ValueError
        return struct.unpack_from(order + "2d", raw, offset)
    except (ValueError, KeyError, IndexError, struct.error):
        raise ValueError("not a WKT or EWKB point") from None


def coarsen_location(value, decimals):
    """Round a point to `decimals` places and return it as WKT. Empty stays empty."""
    point = parse_point(value.strip()) if value.strip() else None
    if point is None:
        return ""
    lon, lat = (round(number, decimals) + 0.0 for number in point)      # + 0.0 turns -0.0 into 0.0
    return f"POINT({lon:.{decimals}f} {lat:.{decimals}f})"


def date_only(value):
    """Reduce a timestamp to YYYY-MM-DD. Empty stays empty."""
    if not value.strip():
        return ""
    match = _TIMESTAMP.fullmatch(value.strip())
    if not match:
        raise ValueError("not a timestamp")
    return date.fromisoformat(match.group(1)).isoformat()


def scrub_text(text, client, ignored_types=()):
    """Replace every detected PII span with its [TYPE] placeholder.

    This calls comprehend_spans() and not detect_patterns_comprehend(): the
    latter falls back to regex only when Comprehend fails, which would publish
    names that were never scanned for.
    """
    if not text.strip():
        return text
    spans = detectors.detect_layered(text)
    for label, pattern in EXTRA_PATTERNS:
        spans.extend((*match.span("pii"), label) for match in pattern.finditer(text))
    # Ignored types go before merging. Afterwards a span found as both DOB and
    # DATE_TIME could carry the ignored label and be let through.
    spans.extend(span for span in comprehend_spans(text, client) if span[2] not in ignored_types)
    return detectors.redact(text, detectors.merge(spans))


def check_config(config, header):
    """Raise unless the config has one valid rule for exactly the columns in `header`."""
    rules = config["columns"]
    unknown = {action for action in rules.values() if action not in ACTIONS}
    if unknown:
        raise DeidentifyError(f"unknown actions in config: {sorted(unknown)}")
    if config["location_decimals"] not in (0, 1, 2):
        raise DeidentifyError("location_decimals must be 0, 1 or 2")
    if len(set(header)) != len(header):
        raise DeidentifyError("duplicate columns in export")
    if set(header) != set(rules):
        raise DeidentifyError(
            f"export columns do not match config: no rule for {sorted(set(header) - set(rules))}, "
            f"missing from export {sorted(set(rules) - set(header))}")


def _reason(exc):
    """Describe an error without its message, which can contain request text."""
    code = getattr(exc, "response", {}).get("Error", {}).get("Code")
    return f"{type(exc).__name__} {code}" if code else type(exc).__name__


def deidentify_csv(csv_text, config, client):
    """Return (de-identified CSV text, row count) for a stage 1 export."""
    reader = csv.reader(io.StringIO(csv_text, newline=""), strict=True)
    header = next(reader, [])
    check_config(config, header)
    ignored = frozenset(config["ignored_entity_types"])

    @lru_cache(maxsize=10_000)                      # repeated text is only sent to Comprehend once
    def scrub(text):
        return scrub_text(text, client, ignored)

    transforms = {
        "keep": lambda value: value,
        "scrub": scrub,
        "date": date_only,
        "location": lambda value: coarsen_location(value, config["location_decimals"]),
    }
    kept = [(index, name, transforms[config["columns"][name]])
            for index, name in enumerate(header) if config["columns"][name] != "drop"]

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([name for _, name, _ in kept])
    rows = 0
    for rows, row in enumerate(reader, start=1):
        if len(row) != len(header):
            raise DeidentifyError(f"row {rows}: expected {len(header)} fields, found {len(row)}")
        result = []
        for index, name, transform in kept:
            try:
                result.append(transform(row[index]))
            except Exception as exc:
                raise DeidentifyError(f"row {rows}, column {name}: {_reason(exc)}") from None
        writer.writerow(result)
    return output.getvalue(), rows
