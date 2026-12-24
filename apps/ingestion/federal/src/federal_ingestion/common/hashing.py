"""Change-detection hashing (spec §7: a changed hash creates a new statute_version row
rather than mutating the old one, preserving full history)."""

import hashlib


def source_hash(raw_text: str) -> str:
    return hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
