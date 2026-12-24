"""Free Law Project / CourtListener citation-lookup client.

Confirms that an LLM-proposed case citation refers to a case that actually
exists, before it is shown to a human editor (mvp-tech-spec.md §6.2 step 2).

This check is necessary but NOT sufficient: a citation can be real while the
case still does not support the claimed proposition (the research report's
17-33% "cites a real case but misstates its holding" hallucination mode).
The human editor's separate sign-off in app/routers/legal_status.py is what
actually closes that gap -- this client only clears the first, automatable
hurdle.

Free tier is 125 req/day authenticated, far too low for bulk verification at
corpus scale (mvp-tech-spec.md §2) -- this client is meant for the editor's
on-demand spot check inside the review queue, not for bulk ingestion.
"""
from dataclasses import dataclass

import httpx

from app.config import settings


class CourtListenerNotConfigured(Exception):
    """Raised when no API token is set. Callers must treat this as 'unverified',
    never as 'verified' -- see app/routers/legal_status.py."""


@dataclass
class CitationLookupResult:
    query: str
    found: bool
    cluster_id: str | None
    case_name: str | None
    absolute_url: str | None
    status: str  # "found" | "not_found" | "ambiguous" | "error"
    raw: dict | None = None


def lookup_citation(citation_text: str, *, timeout: float = 10.0) -> CitationLookupResult:
    """Look up a case citation (e.g. "576 U.S. 644") via CourtListener's
    citation-lookup endpoint.

    Raises CourtListenerNotConfigured if no API token is configured, rather
    than silently returning found=True/False -- an unconfigured client must
    never be mistaken for a verification that actually ran.
    """
    if not settings.courtlistener_api_key:
        raise CourtListenerNotConfigured(
            "COURTLISTENER_API_KEY is not set; cannot verify this citation exists. "
            "This row must stay at verification_status='ai_candidate' until a token "
            "is configured and the lookup succeeds."
        )

    url = f"{settings.courtlistener_base_url}/citation-lookup/"
    headers = {"Authorization": f"Token {settings.courtlistener_api_key}"}

    try:
        response = httpx.post(url, headers=headers, data={"text": citation_text}, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPError as exc:
        return CitationLookupResult(
            query=citation_text, found=False, cluster_id=None, case_name=None,
            absolute_url=None, status="error", raw={"error": str(exc)},
        )

    citations = payload if isinstance(payload, list) else payload.get("citations", [])
    matches = []
    for item in citations:
        clusters = item.get("clusters") or []
        matches.extend(clusters)

    if not matches:
        return CitationLookupResult(
            query=citation_text, found=False, cluster_id=None, case_name=None,
            absolute_url=None, status="not_found", raw=payload,
        )

    first = matches[0]
    return CitationLookupResult(
        query=citation_text,
        found=True,
        cluster_id=str(first.get("id")) if first.get("id") is not None else None,
        case_name=first.get("case_name") or first.get("caseName"),
        absolute_url=first.get("absolute_url"),
        status="ambiguous" if len(matches) > 1 else "found",
        raw=payload,
    )
