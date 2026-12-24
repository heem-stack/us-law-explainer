"""District of Columbia Code bulk XML client (dccouncil/law-xml on GitHub).

Confirmed Tier A source: code.dccouncil.gov explicitly says "Please do not
scrape. Instead, bulk download the HTML or XML," linking to
https://github.com/dccouncil/law-xml. Fetched directly via raw.githubusercontent.com
rather than a git clone, since that's enough for per-title/section access
without pulling the whole repo.

Confirmed structure (fetched us/dc/council/code/titles/1/index.xml and
.../sections/1-101.xml directly):

- A title's `index.xml` is a nested tree of `<container>` elements
  (`<prefix>`, e.g. "Chapter"/"Subchapter"/"Part"/"Subpart", `<num>`,
  `<heading>`), bottoming out in `<xi:include href="./sections/{num}.xml"/>`
  pointing at that section's own file, relative to the title's directory.
- A section file's root is `<section>` with direct children `<num>`
  (e.g. "1-101"), `<heading>`, `<text>` (the statute body), and
  `<annotations>` (history/cross-references -- not mapped to our IR).

This client resolves the `xi:include` references itself (one HTTP GET per
section) rather than using lxml's built-in XInclude processing, so each
section fetch can be rate-limited/retried independently and the recursion
depth is visible to the caller via `max_sections`.
"""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import urljoin

import httpx
from lxml import etree

RAW_BASE = "https://raw.githubusercontent.com/dccouncil/law-xml/main/"


class DcCodeError(RuntimeError):
    pass


class DcCodeClient:
    def __init__(self, *, timeout: float = 30.0, request_delay_seconds: float = 0.2) -> None:
        self._client = httpx.Client(timeout=timeout)
        self._request_delay_seconds = request_delay_seconds

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "DcCodeClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _get_xml(self, url: str, *, expected_root: str) -> etree._Element:
        time.sleep(self._request_delay_seconds)
        resp = self._client.get(url)
        resp.raise_for_status()
        root = etree.fromstring(resp.content)
        root_name = etree.QName(root).localname
        if root_name != expected_root:
            raise DcCodeError(
                f"{url}: expected root element <{expected_root}>, got <{root_name}> -- "
                "the law-xml schema may have changed."
            )
        return root

    def get_title_index(self, title_number: str) -> etree._Element:
        url = urljoin(RAW_BASE, f"us/dc/council/code/titles/{title_number}/index.xml")
        return self._get_xml(url, expected_root="container")

    def get_section(self, title_number: str, href: str) -> etree._Element:
        """`href` as given in an `<xi:include href="...">`, relative to the
        title's own directory (e.g. "./sections/1-101.xml")."""
        base = f"https://raw.githubusercontent.com/dccouncil/law-xml/main/us/dc/council/code/titles/{title_number}/"
        url = urljoin(base, href)
        return self._get_xml(url, expected_root="section")


def _is_element(node: object) -> bool:
    """`container_el`'s children can include XML comments/processing
    instructions (lxml represents those with a non-string `.tag`, e.g. the
    `etree.Comment` factory function) -- `etree.QName()` raises on those, so
    skip anything that isn't a real element before calling it."""
    return isinstance(getattr(node, "tag", None), str)


def _child_text(el: etree._Element, local_name: str) -> str | None:
    """`el.findtext(local_name)` returns None under a default namespace
    (as both section and container files declare) unless the tag is
    namespace-qualified; match on local-name instead so callers don't need
    to know or pass the namespace URI.

    Uses `itertext()` rather than `.text` so nested inline markup inside the
    matched element (e.g. a `<cite>` embedded directly in `<text>` for an
    inline cross-reference) isn't silently dropped -- `.text` alone only
    returns the text before the element's first child."""
    for child in el:
        if _is_element(child) and etree.QName(child).localname == local_name:
            return "".join(child.itertext())
    return None


def _parse_section(section_el: etree._Element) -> dict[str, Any]:
    return {
        "num": (_child_text(section_el, "num") or "").strip(),
        "heading": (_child_text(section_el, "heading") or "").strip() or None,
        "text": (_child_text(section_el, "text") or "").strip(),
    }


def walk_title(
    client: DcCodeClient, title_number: str, *, max_sections: int | None = None
) -> dict[str, Any]:
    """Fetch and fully resolve one title's container tree, inlining each
    section's text via its `xi:include`. Returns a dict tree shaped like:
    {"prefix": "Title", "num": "1", "heading": ..., "containers": [...], "sections": [...]}
    `max_sections` caps how many `xi:include` section fetches are made
    (a full title can have 1000+ sections; this keeps a demo/test run bounded)."""
    root = client.get_title_index(title_number)
    fetched = {"count": 0}

    def _walk(container_el: etree._Element) -> dict[str, Any]:
        node = {
            "prefix": (_child_text(container_el, "prefix") or "").strip() or None,
            "num": (_child_text(container_el, "num") or "").strip() or None,
            "heading": (_child_text(container_el, "heading") or "").strip() or None,
            "containers": [],
            "sections": [],
        }
        for child in container_el:
            if not _is_element(child):
                continue
            tag = etree.QName(child).localname
            if tag == "container":
                node["containers"].append(_walk(child))
            elif tag == "include":
                if max_sections is not None and fetched["count"] >= max_sections:
                    continue
                href = child.get("href")
                if not href:
                    continue
                section_el = client.get_section(title_number, href)
                node["sections"].append(_parse_section(section_el))
                fetched["count"] += 1
        return node

    return _walk(root)
