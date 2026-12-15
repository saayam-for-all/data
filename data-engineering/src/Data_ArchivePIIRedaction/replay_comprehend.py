"""Replay recorded Comprehend responses so the pipeline runs without AWS.

Drop-in for the ``client`` argument of comprehend_pii.comprehend_spans and
detect_patterns_comprehend: anything with detect_pii_entities(Text=, LanguageCode=).
The recording is real DetectPiiEntities output, so for the text it covers the
results are identical to the live service. Text it does not cover raises rather
than returning an empty list, so an unscanned string never looks clean.

    from replay_comprehend import build
    client = build()                 # replay; PII_BACKEND=live for the real thing
"""
import json
import logging
import os

log = logging.getLogger(__name__)

SPANS_FILE = os.environ.get("PII_SPANS_FILE", "comprehend_spans.json")


class NotRecorded(KeyError):
    pass


class ReplayComprehend:
    def __init__(self, path=None):
        self.path = path or SPANS_FILE
        with open(self.path, encoding="utf-8") as fh:
            self._spans = json.load(fh)
        log.info("replaying %d texts from %s", len(self._spans), self.path)

    def detect_pii_entities(self, Text, LanguageCode="en"):
        try:
            recorded = self._spans[Text]
        except KeyError:
            raise NotRecorded(
                f"not in {self.path}: {Text[:60]!r}. Use text from the sample "
                f"export, or have someone with AWS access extend the recording."
            ) from None
        # [begin, end, type] and optionally a fourth element with the score.
        return {"Entities": [{"BeginOffset": s[0], "EndOffset": s[1], "Type": s[2],
                              "Score": s[3] if len(s) > 3 else None}
                             for s in recorded]}

    def covers(self, text):
        return text in self._spans


def build():
    backend = os.environ.get("PII_BACKEND", "replay").lower()
    if backend == "live":
        import boto3                  # only the live path needs boto3
        return boto3.client("comprehend")
    if backend == "replay":
        return ReplayComprehend()
    raise ValueError(f"PII_BACKEND must be replay or live, not {backend!r}")
