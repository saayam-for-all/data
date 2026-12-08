"""Language selection and sync call bound from the Task 5 kit."""

MAX_CHARS = 20_000  # stay well under Comprehend's 100 KB sync limit (UTF-8 can be 4 bytes/char)
_ES_MARKERS = (
    "necesito",
    "nombre es",
    "me llamo",
    "mi hija",
    "mi hijo",
    "tengo",
    "ayuda con",
    " soy ",
)


def pick_language(text):
    """Comprehend PII supports only 'en' and 'es'. Everything else is sent as 'en'."""
    low = f" {text.lower()} "
    return "es" if any(m in low for m in _ES_MARKERS) else "en"


def comprehend_spans(text, client):
    """Scan one whole field. Do not split an identifier or fall back on failure."""
    if len(text) > MAX_CHARS:
        raise ValueError("Text exceeds the supported scan length")
    response = client.detect_pii_entities(Text=text, LanguageCode=pick_language(text))
    entities = response["Entities"]
    if not isinstance(entities, list):
        raise TypeError("Invalid entity list")
    for entity in entities:
        start, end, label = entity["BeginOffset"], entity["EndOffset"], entity["Type"]
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= len(text)
            or not isinstance(label, str)
            or not label
        ):
            raise ValueError("Invalid entity span")
        yield start, end, label
