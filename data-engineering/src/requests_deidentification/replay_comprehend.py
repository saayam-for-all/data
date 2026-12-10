"""Replay recorded Comprehend responses so the pipeline runs without credentials."""
import json
import os


class NotRecorded(KeyError):
    """The input text has no recorded Comprehend response."""


class ReplayComprehend:
    """A Comprehend client backed by recorded responses."""

    def __init__(self, path):
        with open(path, encoding="utf-8") as fh:
            self._spans = json.load(fh)

    def detect_pii_entities(self, Text, LanguageCode="en"):
        try:
            recorded = self._spans[Text]
        except KeyError:
            raise NotRecorded("No recorded Comprehend response for this text") from None
        return {"Entities": [
            {"BeginOffset": span[0], "EndOffset": span[1], "Type": span[2]}
            for span in recorded
        ]}


def aws_client(service):
    """Create a live AWS client at the Lambda boundary."""
    import boto3

    return boto3.client(service)


def build():
    """Select recorded responses by default or use live Comprehend."""
    backend = os.environ.get("PII_BACKEND", "replay").lower()
    if backend == "live":
        return aws_client("comprehend")
    if backend == "replay":
        return ReplayComprehend(os.environ.get("PII_SPANS_FILE", "comprehend_spans.json"))
    raise ValueError(f"PII_BACKEND must be replay or live, not {backend!r}")
