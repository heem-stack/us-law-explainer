"""Client for the Office of the Law Revision Counsel's U.S. Code in USLM XML
format (docs/mvp-tech-spec.md §2, §7).

Free, public domain, bulk download — no API key needed. OLRC publishes one
zip per title (and one combined zip for all titles) per "release point"
(i.e. as of a given Public Law). This client fetches a title's zip, extracts
the single XML member, and hands the bytes to `uslm.parser.parse_uslm`.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass

import httpx

DOWNLOAD_BASE = "https://uscode.house.gov/download"


@dataclass
class ReleasePoint:
    """Identifies a specific OLRC release point, e.g. Public Law 119-162
    (not including 119-155), as published on the Downloads page."""

    congress: int
    public_law_suffix: str  # e.g. "162not155" — copy verbatim from the Downloads page URL

    @property
    def path_segment(self) -> str:
        return f"{self.congress}/{self.public_law_suffix}"


def title_zip_url(title_number: int, release_point: ReleasePoint) -> str:
    title_str = f"{title_number:02d}"
    return (
        f"{DOWNLOAD_BASE}/releasepoints/us/pl/{release_point.path_segment}/"
        f"xml_usc{title_str}@{release_point.congress}-{release_point.public_law_suffix}.zip"
    )


def fetch_title_xml(title_number: int, release_point: ReleasePoint, *, timeout: float = 30.0) -> bytes:
    """Downloads and unzips one U.S. Code title, returning the raw USLM XML bytes."""
    url = title_zip_url(title_number, release_point)
    response = httpx.get(url, timeout=timeout, follow_redirects=True)
    response.raise_for_status()
    return _extract_single_xml_member(response.content)


def _extract_single_xml_member(zip_bytes: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        xml_names = [n for n in zf.namelist() if n.lower().endswith(".xml")]
        if not xml_names:
            raise ValueError("USLM zip did not contain an .xml member")
        return zf.read(xml_names[0])
