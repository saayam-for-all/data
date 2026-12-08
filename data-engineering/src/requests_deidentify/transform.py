"""Apply the reviewed column policy to a stage 1 CSV stream."""

import csv
import json
import re
from datetime import datetime
from math import floor
from pathlib import Path

from . import detectors
from .comprehend_pii import comprehend_spans

POLICY = json.loads(Path(__file__).with_name("config.json").read_text(encoding="utf-8"))
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?"
POINT = re.compile(rf"POINT\s*\(\s*({NUMBER})\s+({NUMBER})\s*\)", re.IGNORECASE)
REFERENCE = re.compile(r"\b(?:SID|REQ)-\d+(?:-\d+)*\b", re.IGNORECASE)
LINK = re.compile(r"\b(?:https?|s3)://\S+", re.IGNORECASE)


def coarse_point(value):
    """Return the center of a one-degree grid cell in longitude/latitude order."""
    match = POINT.fullmatch(value.strip())
    if not match:
        return ""
    lon, lat = map(float, match.groups())
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        return ""
    return f"POINT({min(floor(lon), 179) + 0.5} {min(floor(lat), 89) + 0.5})"


def scrub(text, client, ignored):
    """Combine local rules with successful Comprehend results before merging."""
    if not text.strip():
        return ""
    remote = [s for s in comprehend_spans(text, client) if s[2] not in ignored]
    spans = detectors.detect_layered(text) + remote
    for pattern, label in ((REFERENCE, "ID"), (LINK, "URL"), (POINT, "LOCATION")):
        spans.extend((m.start(), m.end(), label) for m in pattern.finditer(text))
    return detectors.redact(text, detectors.merge(spans))


def transform(source, destination, client, policy=POLICY):
    """Write only classified columns, preserving row order and CSV quoting."""
    reader = csv.reader(source, strict=True)
    header = next(reader, [])
    actions = {}
    for action in ("keep", "date", "location", "text", "drop"):
        for column in policy[action]:
            if column in actions:
                raise ValueError("Conflicting column policies")
            actions[column] = action
    if len(header) != len(actions) or set(header) != set(actions):
        raise ValueError("Unexpected backup schema")

    # A fixed output order also permits stage 1 to reorder its columns.
    fields = [name for name, action in actions.items() if action != "drop"]
    writer = csv.DictWriter(destination, fields, lineterminator="\r\n")
    writer.writeheader()
    ignored = set(policy["ignore_entities"])
    count = 0
    for values in reader:
        if len(values) != len(header):
            raise ValueError("Invalid backup row width")
        row = dict(zip(header, values))
        result = {name: row[name] for name in policy["keep"]}
        for name in policy["date"]:
            value = row[name].strip()
            result[name] = datetime.fromisoformat(value).date().isoformat() if value else ""
        for name in policy["location"]:
            result[name] = coarse_point(row[name])
        for name in policy["text"]:
            result[name] = scrub(row[name], client, ignored)
        writer.writerow(result)
        count += 1
    return count
