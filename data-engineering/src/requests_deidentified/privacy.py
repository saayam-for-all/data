"""Pure transformation rules for the stakeholder archive."""

import re

from . import detectors
from .comprehend_pii import comprehend_spans


POINT = re.compile(r"POINT\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\)\Z", re.I)
COORDINATES = re.compile(r"\bPOINT\(\s*-?\d+(?:\.\d+)?\s+-?\d+(?:\.\d+)?\s*\)", re.I)
LAT_LON = re.compile(r"(?<![\w.])-?\d{1,3}\.\d{4,}\s*,\s*-?\d{1,3}\.\d{4,}(?![\d.])")


def broad_location(point, places):
    """Resolve a WKT point to a state/province, then country, or blank."""
    match = POINT.fullmatch(point or "")
    if not match:
        return "", ""
    longitude, latitude = map(float, match.groups())
    if not -180 <= longitude <= 180 or not -90 <= latitude <= 90:
        return "", ""
    items = places.reverse_geocode(
        QueryPosition=[longitude, latitude], MaxResults=1,
        IntendedUse="Storage", Language="en",
    )["ResultItems"]
    address = items[0].get("Address", {}) if items else {}
    region = address.get("Region") or {}
    country = address.get("Country") or {}
    return region.get("Name", ""), country.get("Name", "")


def mask_text(text, comprehend, broad_names=(), ignored_types=()):
    """Retain surrounding text and apply the Task 5 typed placeholders."""
    if not text.strip():
        return text
    spans = detectors.detect_layered(text)
    for pattern in (COORDINATES, LAT_LON):
        spans.extend((match.start(), match.end(), "LOCATION") for match in pattern.finditer(text))
    broad = {name.strip().casefold() for name in broad_names if name}
    for start, end, kind in comprehend_spans(text, comprehend):
        if kind in ignored_types:
            continue
        if kind == "ADDRESS" and text[start:end].strip().casefold() in broad:
            continue
        spans.append((start, end, kind))
    return detectors.redact(text, detectors.merge(spans))
