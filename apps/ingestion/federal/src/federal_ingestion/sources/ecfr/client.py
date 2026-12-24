"""Client for the eCFR Versioner API (docs/mvp-tech-spec.md §2, §7).

Free, keyless, live-current REST API for the Code of Federal Regulations
(ecfr.gov/api/versioner/v1). Unlike the U.S. Code's static release-point
zips, eCFR is continuously updated, so every fetch should be pinned to an
explicit `as_of` date for reproducibility.
"""

from __future__ import annotations

import httpx

API_BASE = "https://www.ecfr.gov/api/versioner/v1"


def fetch_titles(*, timeout: float = 30.0) -> list[dict]:
    """Returns the full title list with each title's current currency metadata."""
    response = httpx.get(f"{API_BASE}/titles.json", timeout=timeout)
    response.raise_for_status()
    return response.json()["titles"]


def fetch_structure(title_number: int, as_of: str, *, timeout: float = 30.0) -> dict:
    """Returns the hierarchical structure (chapter/subchapter/part/section) for
    one title as of a given date (YYYY-MM-DD)."""
    response = httpx.get(f"{API_BASE}/structure/{as_of}/title-{title_number}.json", timeout=timeout)
    response.raise_for_status()
    return response.json()


def fetch_part_xml(title_number: int, part: str, as_of: str, *, timeout: float = 30.0) -> bytes:
    """Returns the full XML text for one CFR part as of a given date."""
    response = httpx.get(
        f"{API_BASE}/full/{as_of}/title-{title_number}.xml",
        params={"part": part},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.content
