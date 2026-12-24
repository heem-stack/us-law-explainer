"""Legal-status verification queue -- mvp-tech-spec.md §6.2.

Lists case_statute_impact rows where verification_status = 'ai_candidate',
calls CourtListener's citation-lookup API to confirm the cited case exists,
and shows the editor everything needed to separately judge whether the case
actually supports the claimed impact_type. Only a human sign-off here sets
verification_status = 'human_verified'; this router is the ONLY code path to
that state anywhere in the system.
"""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import CaseStatuteImpact, CodeNode, StatuteVersion
from app.schemas import CaseStatuteImpactReviewAction
from app.services.courtlistener import CourtListenerNotConfigured, lookup_citation

router = APIRouter(prefix="/review/legal-status", tags=["legal-status-review"])
templates = Jinja2Templates(directory="app/templates")


def _queue_rows(db: Session) -> list[dict]:
    rows = db.execute(
        select(CaseStatuteImpact, StatuteVersion, CodeNode)
        .join(StatuteVersion, CaseStatuteImpact.statute_version_id == StatuteVersion.id)
        .join(CodeNode, StatuteVersion.code_node_id == CodeNode.id)
        .where(CaseStatuteImpact.verification_status == "ai_candidate")
        .order_by(CaseStatuteImpact.decision_date.desc())
    ).all()
    return [{"impact": impact, "statute": statute, "code_node": code_node} for impact, statute, code_node in rows]


def _citation_check(impact: CaseStatuteImpact) -> dict:
    """Run (or report the absence of) the automated existence check for one row.

    Never raises: a missing/misconfigured CourtListener token, or a network
    failure, is surfaced to the editor as "could not verify" rather than
    silently treated as confirmed. Absence of proof is not proof of absence,
    but it is also not a pass.
    """
    try:
        result = lookup_citation(impact.case_citation)
    except CourtListenerNotConfigured as exc:
        return {"status": "not_configured", "detail": str(exc)}
    return {
        "status": result.status,
        "found": result.found,
        "case_name": result.case_name,
        "absolute_url": result.absolute_url,
        "cluster_id": result.cluster_id,
    }


@router.get("", response_class=HTMLResponse)
def queue(request: Request, db: Session = Depends(get_db)):
    items = _queue_rows(db)
    return templates.TemplateResponse(request, "legal_status_queue.html", {"items": items})


@router.get("/{impact_id}", response_class=HTMLResponse)
def detail(impact_id: UUID, request: Request, db: Session = Depends(get_db)):
    impact = db.get(CaseStatuteImpact, impact_id)
    if impact is None:
        raise HTTPException(404, "case_statute_impact row not found")
    statute = db.get(StatuteVersion, impact.statute_version_id)
    code_node = db.get(CodeNode, statute.code_node_id) if statute else None
    citation_check = _citation_check(impact)
    return templates.TemplateResponse(
        request,
        "legal_status_detail.html",
        {
            "impact": impact,
            "statute": statute,
            "code_node": code_node,
            "citation_check": citation_check,
        },
    )


@router.post("/{impact_id}")
def submit_review(
    impact_id: UUID,
    decision: Literal["verify", "reject"] = Form(...),
    reviewed_by: str = Form(...),
    notes: str = Form(""),
    db: Session = Depends(get_db),
):
    try:
        action = CaseStatuteImpactReviewAction(decision=decision, reviewed_by=reviewed_by, notes=notes or None)
    except ValidationError as exc:
        raise HTTPException(422, exc.errors())

    impact = db.get(CaseStatuteImpact, impact_id)
    if impact is None:
        raise HTTPException(404, "case_statute_impact row not found")

    if action.decision == "verify":
        # Re-run the existence check at sign-off time, not just at page-load time,
        # so a stale page can't be used to verify a citation that was never
        # actually confirmed to exist in this request.
        check = _citation_check(impact)
        if not check.get("found"):
            raise HTTPException(
                422,
                "Cannot mark human_verified: the cited case could not be confirmed to "
                "exist via CourtListener in this request. Configure COURTLISTENER_API_KEY, "
                "or reject this candidate if the citation is wrong.",
            )
        if check.get("status") == "ambiguous":
            # lookup_citation() sets found=True even when there were multiple
            # matches -- "a case exists" is not "this specific cited case is
            # confirmed," so an ambiguous match must block verification the
            # same as a not-found one, not silently resolve to whichever
            # match happened to come first in the API response.
            raise HTTPException(
                422,
                "Cannot mark human_verified: this citation matched more than one case on "
                "CourtListener. Confirm manually which case is meant (see the citation-match "
                "panel), then reject this candidate if it's wrong or note the resolved case "
                "and re-run ingestion with the disambiguated citation.",
            )
        impact.verification_status = "human_verified"
        if check.get("cluster_id"):
            impact.courtlistener_id = check["cluster_id"]
    elif action.decision == "reject":
        impact.verification_status = "rejected"

    impact.reviewed_by = action.reviewed_by
    impact.reviewed_at = datetime.now(timezone.utc)
    impact.notes = action.notes

    db.add(impact)
    db.commit()

    return RedirectResponse(url="/review/legal-status", status_code=303)
