"""Plain-language review queue -- mvp-tech-spec.md §6.1.

Lists plain_language_summary rows where human_reviewed = false, shows the
original statute text side-by-side with the LLM draft and its Flesch-Kincaid
grade-level score, and lets an editor edit/approve/reject. Approval is the
ONLY code path in this entire app that sets human_reviewed = true.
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
from app.models import CodeNode, PlainLanguageSummary, StatuteVersion
from app.schemas import PlainLanguageReviewAction
from app.services.flesch_kincaid import flesch_kincaid_grade, in_target_band

router = APIRouter(prefix="/review/plain-language", tags=["plain-language-review"])
templates = Jinja2Templates(directory="app/templates")


def _queue_rows(db: Session) -> list[dict]:
    rows = db.execute(
        select(PlainLanguageSummary, StatuteVersion, CodeNode)
        .join(StatuteVersion, PlainLanguageSummary.statute_version_id == StatuteVersion.id)
        .join(CodeNode, StatuteVersion.code_node_id == CodeNode.id)
        .where(PlainLanguageSummary.human_reviewed == False)  # noqa: E712
        .order_by(PlainLanguageSummary.created_at.asc())
    ).all()
    out = []
    for summary, statute, code_node in rows:
        grade = flesch_kincaid_grade(summary.summary_text)
        out.append(
            {
                "summary": summary,
                "statute": statute,
                "code_node": code_node,
                "live_grade": grade,
                "in_band": in_target_band(grade),
            }
        )
    return out


@router.get("", response_class=HTMLResponse)
def queue(request: Request, db: Session = Depends(get_db)):
    items = _queue_rows(db)
    return templates.TemplateResponse(
        request, "plain_language_queue.html", {"items": items}
    )


@router.get("/{summary_id}", response_class=HTMLResponse)
def detail(summary_id: UUID, request: Request, db: Session = Depends(get_db)):
    summary = db.get(PlainLanguageSummary, summary_id)
    if summary is None:
        raise HTTPException(404, "plain_language_summary row not found")
    statute = db.get(StatuteVersion, summary.statute_version_id)
    code_node = db.get(CodeNode, statute.code_node_id) if statute else None
    grade = flesch_kincaid_grade(summary.summary_text)
    return templates.TemplateResponse(
        request,
        "plain_language_detail.html",
        {
            "summary": summary,
            "statute": statute,
            "code_node": code_node,
            "live_grade": grade,
            "in_band": in_target_band(grade),
        },
    )


@router.post("/{summary_id}")
def submit_review(
    summary_id: UUID,
    summary_text: str = Form(...),
    decision: Literal["approve", "reject", "save_edit"] = Form(...),
    reviewed_by: str = Form(...),
    db: Session = Depends(get_db),
):
    try:
        action = PlainLanguageReviewAction(
            summary_text=summary_text, decision=decision, reviewed_by=reviewed_by
        )
    except ValidationError as exc:
        raise HTTPException(422, exc.errors())

    summary = db.get(PlainLanguageSummary, summary_id)
    if summary is None:
        raise HTTPException(404, "plain_language_summary row not found")

    was_previously_approved = summary.human_reviewed

    summary.summary_text = action.summary_text
    # Persist the score for the text actually being saved -- it was previously
    # only ever computed live for display and never written back, so the
    # column stayed NULL forever and apps/api had no recorded score to serve.
    summary.reading_grade_level = flesch_kincaid_grade(action.summary_text)

    if action.decision == "approve":
        summary.human_reviewed = True
        summary.reviewed_by = action.reviewed_by
        summary.reviewed_at = datetime.now(timezone.utc)
    elif action.decision == "reject":
        # Rejected drafts stay human_reviewed = false forever: they are never
        # served to end users, and are kept only as an audit trail. An editor
        # who wants a corrected version redrafts it upstream in ingestion.
        summary.human_reviewed = False
        summary.reviewed_by = action.reviewed_by
        summary.reviewed_at = datetime.now(timezone.utc)
    elif was_previously_approved:
        # decision == "save_edit" on a row that was already approved: do NOT
        # let edited, unreviewed text go out under the old approval. Force it
        # back into the review queue -- a human must explicitly re-approve
        # the new text via a fresh "approve" action before it's live again.
        summary.human_reviewed = False
    # decision == "save_edit" on a row that was never approved: just persist
    # the edited text, leave human_reviewed (already false) untouched, let the
    # editor keep iterating before approving.

    db.add(summary)
    db.commit()

    return RedirectResponse(url="/review/plain-language", status_code=303)
