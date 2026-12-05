"""Read PII spans from an injected live or replay Comprehend client."""

MAX_CHARS = 20_000        # stay well under Comprehend's 100 KB sync limit (UTF-8 can be 4 bytes/char)
_ES_MARKERS = ("necesito", "nombre es", "me llamo", "mi hija", "mi hijo", "tengo", "ayuda con", " soy ")


def pick_language(text):
    """Comprehend PII supports only 'en' and 'es'. Everything else is sent as 'en'."""
    low = f" {text.lower()} "
    return "es" if any(m in low for m in _ES_MARKERS) else "en"


def comprehend_spans(text, client, lang=None, max_chars=MAX_CHARS):
    """Return validated PII spans, propagating any client failure."""
    lang = lang or pick_language(text)
    spans = []
    for off in range(0, max(len(text), 1), max_chars):
        chunk = text[off:off + max_chars]
        if not chunk.strip():
            continue
        resp = client.detect_pii_entities(Text=chunk, LanguageCode=lang)
        for entity in resp["Entities"]:
            start, end = entity["BeginOffset"], entity["EndOffset"]
            if not 0 <= start < end <= len(chunk):
                raise ValueError("Invalid PII offsets")
            spans.append((off + start, off + end, entity["Type"]))
    return spans
