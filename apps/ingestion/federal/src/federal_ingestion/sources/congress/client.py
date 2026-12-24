"""Client for the Congress.gov API — bill/legislative status context
(docs/mvp-tech-spec.md §2, §7).

**Needs a free API key.** Sign up at https://api.congress.gov/sign-up/ and
put the key in `.env` as `CONGRESS_GOV_API_KEY` (see `.env.example`). This
pass had no live key available (confirmed: an unauthenticated request to
`api.congress.gov` returns HTTP 403), so `fetch_bill` is untested against a
live response here — `tests/test_congress_parser.py` instead exercises
`parse_bill` against a hand-built mock fixture
(`tests/fixtures/congress_bill_mock.json`) shaped like the API's documented
bill-detail response, clearly labeled as a mock, not a live capture.

This source is legislative *process* context (bill status, sponsors, latest
action) — not codified statute text — so it does not feed `statute_version`
rows the way USLM/eCFR do; it is normalized into its own lightweight IR
shape in `parser.py` for the review/citation layer to consume later.
"""

from __future__ import annotations

import os

import httpx

API_BASE = "https://api.congress.gov/v3"


class MissingAPIKeyError(RuntimeError):
    def __init__(self) -> None:
        super().__init__(
            "CONGRESS_GOV_API_KEY is not set. Get a free key at "
            "https://api.congress.gov/sign-up/ and put it in .env (see .env.example)."
        )


def fetch_bill(congress: int, bill_type: str, bill_number: int, *, timeout: float = 30.0) -> dict:
    """GET /bill/{congress}/{billType}/{billNumber} — requires CONGRESS_GOV_API_KEY."""
    api_key = os.environ.get("CONGRESS_GOV_API_KEY")
    if not api_key:
        raise MissingAPIKeyError()
    response = httpx.get(
        f"{API_BASE}/bill/{congress}/{bill_type}/{bill_number}",
        params={"api_key": api_key, "format": "json"},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()
