"""Data-quality screens run on every record before it is loaded.

A 'reject' never reaches the database; a 'warn' loads and is counted. Nothing
is dropped silently: the counts are printed, and rejects make a load partial."""

from __future__ import annotations

import re
from collections import Counter

from law_engine.model import LawRecord

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_MOJIBAKE = re.compile("\ufffd|â€|Ã[\x80-\xbf]")
_MARKUP = re.compile(r"</?(?:p|div|span|td|tr|br|table)\b[^>]*>", re.I)


class Screens:
    def __init__(self) -> None:
        self.rejects: Counter[str] = Counter()
        self.warnings: Counter[str] = Counter()
        self._seen: set[str] = set()

    def accept(self, r: LawRecord) -> bool:
        reason = None
        if not r.text.strip():
            reason = "empty_text"
        elif not r.citation or not r.identifier:
            reason = "no_citation"
        elif r.identifier in self._seen:
            reason = "duplicate_identifier"
        elif "\x00" in r.text:
            reason = "nul_byte"
        if reason:
            self.rejects[reason] += 1
            return False
        self._seen.add(r.identifier)
        if not r.heading:
            self.warnings["no_heading"] += 1
        if not r.source_url:
            self.warnings["no_source_link"] += 1
        if _CONTROL.search(r.text):
            self.warnings["control_characters"] += 1
        if _MOJIBAKE.search(r.text):
            self.warnings["broken_encoding"] += 1
        if _MARKUP.search(r.text):
            self.warnings["leftover_markup"] += 1
        return True
