"""Adapted from the Task 5 Comprehend replay client in the offline kit."""

import json


class NotRecorded(KeyError):
    pass


class ReplayComprehend:
    def __init__(self, path):
        with open(path, encoding="utf-8") as fh:
            self._spans = json.load(fh)

    def detect_pii_entities(self, Text, LanguageCode="en"):
        try:
            recorded = self._spans[Text]
        except KeyError:
            raise NotRecorded("Text is missing from the Comprehend recording") from None
        # [begin, end, type] and optionally a fourth element with the score.
        return {"Entities": [{"BeginOffset": s[0], "EndOffset": s[1], "Type": s[2],
                              "Score": s[3] if len(s) > 3 else None}
                             for s in recorded]}

    def covers(self, text):
        return text in self._spans
