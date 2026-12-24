"""Change-detection hashing (spec §7: a changed hash creates a new statute_version
row rather than mutating the old one, preserving full history). Identical algorithm
to the federal app's own copy, so a source_hash computed here is comparable if the
two are ever reconciled in a shared normalize step."""

import hashlib


def source_hash(raw_text: str) -> str:
    return hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
