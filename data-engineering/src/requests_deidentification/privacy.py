import re


POINT = re.compile(r"POINT\(([^\s]+) ([^\s]+)\)")
SPANISH = re.compile(r"\b(?:me llamo|mi nombre|necesito|ayuda con|mi hij[oa]|vivo en)\b", re.I)
PII_PATTERNS = re.compile(
    r"[\w.+%-]+@[\w.-]+\.[a-z]{2,}"
    r"|\b[\w.-]+\s+(?:\[at\]|\(at\)|at)\s+[\w.-]+\s+(?:\[dot\]|\(dot\)|dot)\s+[a-z]{2,}\b"
    r"|(?<!\w)(?:\+\d{1,3}[ .-]?)?(?:\(\d{3}\)[ .-]?|\d{3}[ .-]?)\d{3}[ .-]?\d{4}(?!\d)"
    r"|(?<!\w)\+(?:\d[ .-]?){7,14}\d(?!\d)"
    r"|\b\d{3}-\d{2}-\d{4}\b"
    r"|\b(?:zero|one|two|three|four|five|six|seven|eight|nine)"
    r"(?:[ ,.-]+(?:zero|one|two|three|four|five|six|seven|eight|nine)){6,}\b"
    r"|\b(?:P\.?\s*O\.?\s+Box\s+\d+|\d{1,6}\s+(?:[\w'’-]+\s+){1,4}?"
    r"(?:street|st|avenue|ave|lane|ln|drive|dr|road|rd|boulevard|blvd|court|ct|way)\b"
    r"(?:\.?,?\s+(?:(?:apt|unit|suite)\.?\s+#?|#)[\w-]+)?)"
    r"|\bPOINT\(\s*-?\d+(?:\.\d+)?\s+-?\d+(?:\.\d+)?\s*\)"
    r"|(?<![\w.])-?\d{1,3}\.\d{4,}\s*,\s*-?\d{1,3}\.\d{4,}(?![\d.])"
    r"|\b(?:dob|date of birth|born on|fecha de nacimiento)\s*(?:is\s+|[:=]\s*)?"
    r"(?P<birth_date>\d{1,4}[-/.]\d{1,2}[-/.]\d{2,4}|[a-z]+\s+\d{1,2},?\s+\d{4})",
    re.IGNORECASE,
)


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


def mask_text(text, comprehend, broad_names):
    """Mask detected spans while retaining the surrounding request text."""
    if not text.strip():
        return text

    spans = [match.span(match.lastgroup or 0) for match in PII_PATTERNS.finditer(text)]
    language = "es" if SPANISH.search(text) else "en"
    for entity in comprehend.detect_pii_entities(Text=text, LanguageCode=language)["Entities"]:
        start, end = entity["BeginOffset"], entity["EndOffset"]
        if not 0 <= start < end <= len(text):
            raise ValueError("Invalid PII offsets")
        kind = entity["Type"]
        if kind in {"DATE_TIME", "AGE"}:
            continue
        if kind == "ADDRESS" and text[start:end].strip().casefold() in broad_names:
            continue
        spans.append((start, end))

    merged = []
    for start, end in sorted(spans):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))

    for start, end in reversed(merged):
        text = text[:start] + "[REDACTED]" + text[end:]
    return text
