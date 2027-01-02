"""Free Law Project / CourtListener citation-lookup client.

Confirms that a proposed case citation refers to a case that actually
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
import re
from dataclasses import dataclass, field, replace
from datetime import date

import httpx

from app.config import settings


class CourtListenerNotConfigured(Exception):
    """Raised when no API token is set. Callers must treat this as 'unverified',
    never as 'verified' -- see app/routers/legal_status.py."""


@dataclass
class CaseMatch:
    cluster_id: str
    case_name: str
    date_filed: str  # "2021-06-23", or "" when CourtListener gives none
    absolute_url: str | None


@dataclass
class CitationLookupResult:
    query: str
    found: bool
    cluster_id: str | None
    case_name: str | None
    absolute_url: str | None
    status: str  # "found" | "not_found" | "ambiguous" | "error"
    raw: dict | None = None
    matches: list[CaseMatch] = field(default_factory=list)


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
    matches: dict[str, CaseMatch] = {}
    for item in citations:
        for cluster in item.get("clusters") or []:
            if cluster.get("id") is None:
                continue
            match = CaseMatch(
                cluster_id=str(cluster["id"]),
                case_name=cluster.get("case_name") or cluster.get("caseName") or "",
                date_filed=str(cluster.get("date_filed") or "")[:10],
                absolute_url=cluster.get("absolute_url"),
            )
            matches.setdefault(match.cluster_id, match)

    if not matches:
        return CitationLookupResult(
            query=citation_text, found=False, cluster_id=None, case_name=None,
            absolute_url=None, status="not_found", raw=payload,
        )

    result = CitationLookupResult(
        query=citation_text, found=True, cluster_id=None, case_name=None, absolute_url=None,
        status="ambiguous", raw=payload, matches=list(matches.values()),
    )
    return _settled(result, result.matches[0]) if len(matches) == 1 else result


def _settled(result: CitationLookupResult, match: CaseMatch) -> CitationLookupResult:
    return replace(
        result, status="found", cluster_id=match.cluster_id,
        case_name=match.case_name, absolute_url=match.absolute_url,
    )


def _parties(case_name: str) -> list[set[str]]:
    """The words naming each side: "Collins v. Yellen" gives [{"collins"}, {"yellen"}]."""
    sides = re.split(r"\s+(?:v|vs)\.?\s+", case_name.lower())
    ignored = {"the", "of", "and", "et", "al", "inc", "llc", "co", "corp", "ltd"}
    return [set(re.findall(r"[a-z0-9]+", side.replace("'", "").replace("’", ""))) - ignored for side in sides]


def same_case_name(one: str, other: str) -> bool:
    """Whether both names have the same sides, allowing one to be the shorter form.

    "Collins v. Yellen" is "Collins v. Yellen, Secretary of the Treasury". When in
    doubt this says no, and the editor chooses.
    """
    first, second = _parties(one), _parties(other)
    return len(first) == len(second) and all(a and b and (a <= b or b <= a) for a, b in zip(first, second))


def settle_by_name(result: CitationLookupResult, case_name: str, decision_date: date) -> CitationLookupResult:
    """Pick the one record that has the case's name, when a citation matches several.

    CourtListener can hold the same decision twice, so records with that name count
    as one case when they have the same date. Same name but different dates: only the
    records from the day of the decision count. Anything else stays ambiguous.
    """
    if result.status != "ambiguous":
        return result
    named = [match for match in result.matches if same_case_name(match.case_name, case_name)]
    if len(named) > 1 and (len({match.date_filed for match in named}) > 1 or not named[0].date_filed):
        named = [match for match in named if match.date_filed == decision_date.isoformat()]
    return _settled(result, named[0]) if named else result


def settle_by_choice(result: CitationLookupResult, cluster_id: str) -> CitationLookupResult:
    """The record an editor chose, if it is one of those CourtListener just returned."""
    if result.status != "ambiguous":
        return result
    chosen = next((match for match in result.matches if match.cluster_id == cluster_id), None)
    return _settled(result, chosen) if chosen else result
