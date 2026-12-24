"""Michigan Compiled Laws (MCL) bulk XML client.

Confirmed Tier A source: `https://www.legislature.mi.gov/documents/mcl/`
hosts one `Chapter N.xml` file per chapter (note the literal space in the
filename, URL-encoded as `%20`), utf-16 encoded. The legislature's own
Automated Data Collection Policy (legislature.mi.gov/Home/
AutomatedDataCollectionPolicy) permits automated collection subject to a
hard 1 request/second limit and no uptime guarantee -- `MiLegislatureClient`
enforces that limit itself rather than leaving it to the caller.

XML schema, confirmed by fetching `Chapter 5.xml` directly:

    <MCLChapterInfo>
        <DocumentID>813</DocumentID>
        <Repealed>false</Repealed>
        <Name>5</Name>                      <!-- chapter number -->
        <Title>EMERGENCY APPROPRIATIONS</Title>
        <MCLDocumentInfoCollection>
            <MCLStatuteInfo>
                <DocumentID>814</DocumentID>
                <Repealed>true</Repealed>
                <Name>Act 120 of 1937</Name>
                <Heading>APPROPRIATIONS FOR EMERGENCY PURPOSES</Heading>
                <LongTitle>5.1-5.5 Repealed. ...</LongTitle>
                <ShortTitle />
                <HistoryText />
                <Commentary />
                <EditorsNotes />
                <MCLDocumentInfoCollection>
                    <!-- recurses: an Act's own sections nest the same way -->
                </MCLDocumentInfoCollection>
            </MCLStatuteInfo>
        </MCLDocumentInfoCollection>
    </MCLChapterInfo>

**Caveat, flagged rather than guessed around:** the sample fetched for this
client (Chapter 5, a short, mostly-repealed chapter) only showed act-level
`MCLStatuteInfo` entries with no individual section body text -- the element
name that holds an *individual section's* statutory text (as opposed to
`LongTitle`/`Commentary`/descriptive fields) was not observed and is not
asserted here. `_statute_text()` below concatenates the descriptive fields
that were confirmed present and documents this gap; re-verify against a
chapter with live, non-repealed section text before trusting this for
anything beyond structure/citation extraction.
"""

from __future__ import annotations

import time
import urllib.parse
from typing import Any

import httpx
from lxml import etree

BASE_URL = "https://www.legislature.mi.gov/documents/mcl/"

# Per legislature.mi.gov/Home/AutomatedDataCollectionPolicy: max 1 req/sec.
_MIN_REQUEST_INTERVAL_SECONDS = 1.0


class MichiganApiError(RuntimeError):
    pass


class MiLegislatureClient:
    def __init__(self, *, timeout: float = 30.0) -> None:
        self._client = httpx.Client(timeout=timeout)
        self._last_request_at: float | None = None

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "MiLegislatureClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _throttle(self) -> None:
        if self._last_request_at is not None:
            elapsed = time.monotonic() - self._last_request_at
            if elapsed < _MIN_REQUEST_INTERVAL_SECONDS:
                time.sleep(_MIN_REQUEST_INTERVAL_SECONDS - elapsed)
        self._last_request_at = time.monotonic()

    def get_chapter_xml(self, chapter_number: str) -> bytes:
        """Fetch `Chapter {chapter_number}.xml`'s raw bytes (utf-16 encoded;
        returned as bytes so lxml can read the XML declaration itself rather
        than being told the wrong encoding by us)."""
        self._throttle()
        filename = f"Chapter {chapter_number}.xml"
        url = BASE_URL + urllib.parse.quote(filename)
        resp = self._client.get(url)
        resp.raise_for_status()
        return resp.content


def _statute_text(statute_el: etree._Element) -> str:
    """Confirmed descriptive fields only (see module docstring caveat)."""
    parts = []
    for tag in ("LongTitle", "ShortTitle", "HistoryText", "Commentary", "EditorsNotes"):
        el = statute_el.find(tag)
        if el is not None and el.text and el.text.strip():
            parts.append(el.text.strip())
    return "\n".join(parts)


def parse_chapter(xml_bytes: bytes) -> dict[str, Any]:
    """Parse one `Chapter N.xml` payload into a plain dict tree:
    {"name": ..., "title": ..., "repealed": bool, "statutes": [ ... nested ... ]}
    Kept source-dialect-shaped (not yet IR) so `adapter.py` owns the mapping
    onto `common.ir`, matching the separation of parsing from normalization
    used by the federal app and by ny/client.py."""
    root = etree.fromstring(xml_bytes)
    if root.tag != "MCLChapterInfo":
        raise MichiganApiError(f"unexpected root element {root.tag!r}, expected MCLChapterInfo")

    def _parse_statute(el: etree._Element) -> dict[str, Any]:
        children_collection = el.find("MCLDocumentInfoCollection")
        children = []
        if children_collection is not None:
            children = [_parse_statute(c) for c in children_collection.findall("MCLStatuteInfo")]
        return {
            "name": (el.findtext("Name") or "").strip(),
            "heading": (el.findtext("Heading") or "").strip() or None,
            "repealed": (el.findtext("Repealed") or "false").strip().lower() == "true",
            "text": _statute_text(el),
            "children": children,
        }

    collection = root.find("MCLDocumentInfoCollection")
    statutes = []
    if collection is not None:
        statutes = [_parse_statute(s) for s in collection.findall("MCLStatuteInfo")]

    return {
        "name": (root.findtext("Name") or "").strip(),
        "title": (root.findtext("Title") or "").strip() or None,
        "repealed": (root.findtext("Repealed") or "false").strip().lower() == "true",
        "statutes": statutes,
    }
