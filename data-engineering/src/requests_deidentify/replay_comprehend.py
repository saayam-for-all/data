"""Replay recorded Comprehend responses so the pipeline runs without AWS.

Drop-in for the ``client`` argument of the stage 2 scrubber: anything with detect_pii_entities(Text=, LanguageCode=).
The recording is real DetectPiiEntities output, so for the text it covers the
results reflect the recorded service response. Text it does not cover raises rather
than returning an empty list, so an unscanned string never looks clean.

    from requests_deidentify.replay_comprehend import build
    client = build()                 # replay; PII_BACKEND=live for the real thing
"""

import json
import os


class NotRecorded(KeyError):
    """Input text is missing from the replay fixture."""


class ReplayComprehend:
    """Provide the same entity response shape as DetectPiiEntities."""

    def __init__(self, path=None):
        self.path = path or os.environ.get("PII_SPANS_FILE", "comprehend_spans.json")
        with open(self.path, encoding="utf-8") as fh:
            self._spans = json.load(fh)

    def detect_pii_entities(self, Text, LanguageCode="en"):
        try:
            recorded = self._spans[Text]
        except KeyError:
            raise NotRecorded("No recorded Comprehend response") from None
        # [begin, end, type] and optionally a fourth element with the score.
        return {
            "Entities": [
                {
                    "BeginOffset": s[0],
                    "EndOffset": s[1],
                    "Type": s[2],
                    "Score": s[3] if len(s) > 3 else None,
                }
                for s in recorded
            ]
        }


def build():
    """Use the supplied offline recording unless live mode is explicit."""
    backend = os.environ.get("PII_BACKEND", "replay").lower()
    if backend == "live":
        import boto3  # only the live path needs boto3

        return boto3.client("comprehend")
    if backend == "replay":
        return ReplayComprehend()
    raise ValueError(f"PII_BACKEND must be replay or live, not {backend!r}")
