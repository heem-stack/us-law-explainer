"""Legal-status verification queue -- mvp-tech-spec.md §6.2.

Lists case_statute_impact rows where verification_status = 'ai_candidate',
calls CourtListener's citation-lookup API to confirm the cited case exists,
and shows the editor everything needed to separately judge whether the case
actually supports the claimed impact_type. Only a human sign-off here sets
verification_status = 'human_verified'; this router is the ONLY code path to
that state anywhere in the system.

Cases can also be added by hand. They start as 'ai_candidate' (the schema's
only unverified status) and pass through exactly the same check.
"""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, defer

from app.auth import current_reviewer
from app.db import get_db
from app.models import CaseStatuteImpact, CodeNode, StatuteVersion
from app.schemas import CaseCandidateCreate
from app.services.citations import CitationNotResolved, current_version, resolve_law
from app.services.courtlistener import (
    CourtListenerNotConfigured,
    lookup_citation,
    settle_by_choice,
    settle_by_name,
)
from app.web import error_messages, templates

router = APIRouter(prefix="/review/legal-status", tags=["legal-status-review"])

PAGE_SIZE = 100
IMPACT_LABELS = {
    "struck_down_whole": "Struck down completely",
    "struck_down_in_part": "Struck down in part",
    "narrowed": "Narrowed",
    "upheld": "Upheld",
}
QUEUE_STATUS = {"waiting": "ai_candidate", "verified": "human_verified", "rejected": "rejected"}


def _citation_check(impact: CaseStatuteImpact, chosen_id: str = "") -> dict:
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
    result = settle_by_name(result, impact.case_name, impact.decision_date)
    result = settle_by_choice(result, chosen_id)
    return {
        "status": result.status,
        "found": result.found,
        "case_name": result.case_name,
        "absolute_url": result.absolute_url,
        "cluster_id": result.cluster_id,
        "matches": result.matches,
    }


@router.get("", response_class=HTMLResponse)
def queue(
    request: Request,
    show: Literal["waiting", "verified", "rejected"] = "waiting",
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(CaseStatuteImpact, StatuteVersion, CodeNode)
        .join(StatuteVersion, CaseStatuteImpact.statute_version_id == StatuteVersion.id)
        .join(CodeNode, StatuteVersion.code_node_id == CodeNode.id)
        .options(defer(StatuteVersion.raw_text))
        .where(CaseStatuteImpact.verification_status == QUEUE_STATUS[show])
        .order_by(CaseStatuteImpact.decision_date.desc(), CaseStatuteImpact.id)
        .limit(PAGE_SIZE + 1)
    ).all()
    return templates.TemplateResponse(
        request,
        "legal_status_queue.html",
        {
            "items": [{"impact": impact, "code_node": code_node} for impact, _, code_node in rows[:PAGE_SIZE]],
            "more": len(rows) > PAGE_SIZE,
            "show": show,
            "impact_labels": IMPACT_LABELS,
        },
    )


def _new_case_page(request: Request, values: dict, *, status_code: int = 200, **context):
    return templates.TemplateResponse(
        request,
        "legal_status_new.html",
        {"values": values, "impact_labels": IMPACT_LABELS, **context},
        status_code=status_code,
    )


@router.get("/new", response_class=HTMLResponse)
def new_case_form(request: Request, citation: str = ""):
    return _new_case_page(request, {"citation": citation})


@router.post("/new")
def add_case(
    request: Request,
    citation: str = Form(""),
    code_node_id: str = Form(""),
    case_name: str = Form(""),
    case_citation: str = Form(""),
    court: str = Form(""),
    decision_date: str = Form(""),
    impact_type: str = Form(""),
    explanation: str = Form(""),
    notes: str = Form(""),
    reviewer: str = Depends(current_reviewer),
    db: Session = Depends(get_db),
):
    typed = {
        "case_name": case_name, "case_citation": case_citation, "court": court,
        "decision_date": decision_date, "impact_type": impact_type,
        "explanation": explanation, "notes": notes,
    }
    values = {**typed, "citation": citation, "code_node_id": code_node_id}
    errors: list[str] = []
    candidates = []
    version = None

    if not citation.strip():
        errors.append("Law: this is required.")
    else:
        try:
            version = current_version(db, resolve_law(db, citation, code_node_id).id)
            if version is None:
                errors.append("That citation has no text on file. Use the citation of a single section.")
        except CitationNotResolved as exc:
            errors.append(str(exc))
            candidates = exc.candidates
    try:
        case = CaseCandidateCreate(**typed)
    except ValidationError as exc:
        errors += error_messages(exc)
    if errors:
        return _new_case_page(request, values, errors=errors, candidates=candidates, status_code=422)

    duplicate = db.scalar(
        select(CaseStatuteImpact.id)
        .where(
            CaseStatuteImpact.statute_version_id == version.id,
            func.lower(CaseStatuteImpact.case_citation) == case.case_citation.lower(),
        )
        .limit(1)
    )
    if duplicate:
        return _new_case_page(request, values, duplicate_id=duplicate, status_code=422)

    impact = CaseStatuteImpact(
        statute_version_id=version.id,
        verification_status="ai_candidate",
        **case.model_dump(exclude={"notes"}),
        notes=f"Added by hand by {reviewer}. {case.notes}".strip(),
    )
    db.add(impact)
    db.commit()
    return RedirectResponse(url=f"/review/legal-status/{impact.id}", status_code=303)


def _detail_page(
    request: Request,
    db: Session,
    impact: CaseStatuteImpact,
    *,
    check: dict | None = None,
    typed_notes: str | None = None,
    typed_explanation: str | None = None,
    error: str | None = None,
    status_code: int = 200,
):
    statute = db.get(StatuteVersion, impact.statute_version_id)
    return templates.TemplateResponse(
        request,
        "legal_status_detail.html",
        {
            "impact": impact,
            "statute": statute,
            "code_node": db.get(CodeNode, statute.code_node_id),
            "citation_check": check or _citation_check(impact),
            "impact_labels": IMPACT_LABELS,
            "notes": (impact.notes or "") if typed_notes is None else typed_notes,
            "explanation": (impact.explanation or "") if typed_explanation is None else typed_explanation,
            "error": error,
        },
        status_code=status_code,
    )


@router.get("/{impact_id}", response_class=HTMLResponse)
def detail(impact_id: UUID, request: Request, db: Session = Depends(get_db)):
    impact = db.get(CaseStatuteImpact, impact_id)
    if impact is None:
        raise HTTPException(404, "That case entry does not exist.")
    return _detail_page(request, db, impact)


@router.post("/{impact_id}")
def submit_review(
    impact_id: UUID,
    request: Request,
    decision: Literal["verify", "reject", "reopen"] = Form(...),
    explanation: str = Form(""),
    notes: str = Form(""),
    cluster_id: str = Form(""),
    reviewer: str = Depends(current_reviewer),
    db: Session = Depends(get_db),
):
    # Locked so two editors deciding at once cannot both pass the state check.
    impact = db.get(CaseStatuteImpact, impact_id, with_for_update=True)
    if impact is None:
        raise HTTPException(404, "That case entry does not exist.")

    allowed = {
        "ai_candidate": {"verify", "reject"},
        "human_verified": {"reject"},
        "rejected": {"reopen"},
    }[impact.verification_status]
    if decision not in allowed:
        return _detail_page(
            request,
            db,
            impact,
            error="Someone already decided on this case, so nothing was changed. Its current state is shown here.",
            status_code=409,
        )

    if decision == "verify":
        if not explanation.strip():
            return _detail_page(
                request,
                db,
                impact,
                typed_notes=notes,
                typed_explanation=explanation,
                error="Say what the ruling means before you publish it. Readers see those words.",
                status_code=422,
            )
        # Re-run the existence check at sign-off time, not just at page-load time,
        # so a stale page can't be used to verify a citation that was never
        # actually confirmed to exist in this request. An ambiguous match blocks
        # too: "a case exists" is not "this specific cited case is confirmed".
        check = _citation_check(impact, cluster_id)
        if check["status"] != "found" or not check.get("found"):
            reason = {
                "ambiguous": "this citation matches more than one case on CourtListener. Choose the right one "
                "under step 1, or reject it if none is.",
                "not_configured": "the CourtListener check is not set up (COURTLISTENER_API_KEY).",
                "not_found": "CourtListener has no case with this citation. Reject it if the citation is wrong.",
            }.get(check["status"], "CourtListener could not be reached. Try again later.")
            return _detail_page(
                request,
                db,
                impact,
                check=check,
                typed_notes=notes,
                typed_explanation=explanation,
                error=f"Not confirmed: {reason}",
                status_code=422,
            )
        impact.verification_status = "human_verified"
        impact.explanation = explanation.strip()
        if check.get("cluster_id"):
            impact.courtlistener_id = check["cluster_id"]
    elif decision == "reject":
        impact.verification_status = "rejected"
    else:
        impact.verification_status = "ai_candidate"

    reopened = decision == "reopen"
    impact.reviewed_by = None if reopened else reviewer
    impact.reviewed_at = None if reopened else datetime.now(timezone.utc)
    impact.notes = notes.strip() or None
    db.commit()

    return RedirectResponse(url="/review/legal-status", status_code=303)
