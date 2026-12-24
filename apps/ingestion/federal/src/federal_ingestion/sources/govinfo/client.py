"""Client for GovInfo's Bulk Data Repository — Federal Register and Statutes
at Large (docs/mvp-tech-spec.md §2, §7).

IMPORTANT, and worth flagging since the spec's source table says otherwise:
the **Bulk Data Repository** itself (`www.govinfo.gov/bulkdata/...`) is
**keyless** — confirmed by direct fetch during this pass (e.g. the directory
listing at https://www.govinfo.gov/bulkdata/json/FR/2026/01 and the files it
points to both return 200 with no credentials). The **api.govinfo.gov**
*search/metadata* REST API is the one that needs a free api.data.gov key
(`GOVINFO_API_KEY`, see `.env.example`) — it's useful for looking up a
specific package by citation, but is not required for the bulk XML itself.

This client therefore has two independent halves:
  - `fetch_bulk_listing` / `fetch_bulk_file`: keyless, used for actual ingestion.
  - `fetch_package_summary`: keyed, used only for citation/metadata lookup;
    raises `MissingAPIKeyError` with a clear pointer to `.env.example` if no
    key is configured. A mocked response fixture is used in tests so the
    parsing logic for its JSON shape is still covered without a live key.
"""

from __future__ import annotations

import os

import httpx

BULK_BASE = "https://www.govinfo.gov/bulkdata"
API_BASE = "https://api.govinfo.gov"


class MissingAPIKeyError(RuntimeError):
    def __init__(self, env_var: str):
        super().__init__(
            f"{env_var} is not set. Get a free key at https://api.data.gov/signup/ "
            f"and put it in .env (see .env.example) to use the api.govinfo.gov search API. "
            f"Not needed for bulk XML fetches via fetch_bulk_listing/fetch_bulk_file."
        )


def fetch_bulk_listing(path: str, *, timeout: float = 30.0) -> list[dict]:
    """Lists files/subfolders under a Bulk Data Repository path, e.g.
    `FR/2026/01` or `STATUTE/138`. Keyless."""
    response = httpx.get(
        f"{BULK_BASE}/json/{path.strip('/')}",
        headers={"Accept": "application/json"},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()["files"]


def fetch_bulk_file(url: str, *, timeout: float = 60.0) -> bytes:
    """Fetches one bulk-data file (an entry's `link` from `fetch_bulk_listing`). Keyless."""
    response = httpx.get(url, timeout=timeout)
    response.raise_for_status()
    return response.content


def federal_register_day_url(year: int, month: int, day: int) -> str:
    return f"{BULK_BASE}/FR/{year}/{month:02d}/FR-{year}-{month:02d}-{day:02d}.xml"


def statutes_at_large_volume_url(volume: int) -> str:
    return f"{BULK_BASE}/STATUTE/{volume}/STATUTE-{volume}.xml"


def fetch_package_summary(package_id: str, *, timeout: float = 30.0) -> dict:
    """GET /packages/{packageId}/summary — requires GOVINFO_API_KEY."""
    api_key = os.environ.get("GOVINFO_API_KEY")
    if not api_key:
        raise MissingAPIKeyError("GOVINFO_API_KEY")
    response = httpx.get(
        f"{API_BASE}/packages/{package_id}/summary",
        params={"api_key": api_key},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()
