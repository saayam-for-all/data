import re

if __package__:
    from .comprehend_pii import comprehend_spans
    from .detectors import detect_layered, redact
else:
    from comprehend_pii import comprehend_spans
    from detectors import detect_layered, redact


POINT = re.compile(r"POINT\(([^\s]+) ([^\s]+)\)")
ARCHIVE_ID = re.compile(r"\b(?:REQ|SID)-[A-Z0-9]+(?:[-_][A-Z0-9]+)*\b", re.I)
LINK = re.compile(r"""\b(?:https?|s3)://[^\s<>"“”‘’]+""", re.I)
FROM_CUE = re.compile(r"\bfrom\s+$", re.I)
EXACT_COORDINATES = re.compile(
    r"\bPOINT\(\s*-?\d+(?:\.\d+)?\s+-?\d+(?:\.\d+)?\s*\)"
    r"|(?<![\w.])-?\d{1,3}\.\d{4,}\s*,\s*-?\d{1,3}\.\d{4,}(?![\d.])", re.I,
)


def link_spans(text):
    """Keep sentence punctuation and enclosing brackets outside the URL span."""
    for match in LINK.finditer(text):
        link = match.group()
        excess = {end: link.count(end) - link.count(start) for start, end in ("()", "[]", "{}")}
        end = len(link)
        while end:
            char = link[end - 1]
            if excess.get(char, 0) > 0:
                excess[char] -= 1
            elif char not in ".,;:!?'":
                break
            end -= 1
        yield match.start(), match.start() + end, "URL"


def broad_location(value, places):
    """Return only state/province and country labels from an archive point."""
    point = POINT.fullmatch(value)
    if not point:
        return "", ""
    try:
        lon, lat = map(float, point.groups())
    except ValueError:
        return "", ""
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        return "", ""

    matches = places.reverse_geocode(
        QueryPosition=[lon, lat], MaxResults=1, IntendedUse="Storage", Language="en",
        Filter={"IncludePlaceTypes": ["Locality"]},
    )["ResultItems"]
    address = matches[0].get("Address", {}) if matches else {}
    return address.get("Region", {}).get("Name", ""), address.get("Country", {}).get("Name", "")


def mask_text(text, comprehend, broad_names, ignored_types):
    """Mask detected spans while retaining the surrounding request text."""
    if not text.strip():
        return text

    service_spans = comprehend_spans(text, comprehend)
    broad_addresses = {
        (start, end) for start, end, kind in service_spans
        if kind == "ADDRESS" and text[start:end].strip().casefold() in broad_names
    }
    service_names = [(start, end) for start, end, kind in service_spans if kind == "NAME"]
    local_spans = []
    for start, end, kind in detect_layered(text):
        if (kind == "NAME" and (start, end) in broad_addresses and FROM_CUE.search(text[:start])
                and not any(left < end and start < right for left, right in service_names)):
            continue
        local_spans.append((start, end, kind))
    local_spans.extend((*match.span(), "ADDRESS") for match in EXACT_COORDINATES.finditer(text))
    local_spans.extend((*match.span(), "ID") for match in ARCHIVE_ID.finditer(text))
    local_spans.extend(link_spans(text))
    spans = list(local_spans)
    for start, end, kind in service_spans:
        if kind in ignored_types:
            continue
        if kind == "ADDRESS" and (start, end) in broad_addresses:
            continue
        if not any(left <= start and end <= right for left, right, _ in local_spans):
            spans.append((start, end, kind))
    return redact(text, spans)
