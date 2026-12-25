"""Plain-language review queue -- mvp-tech-spec.md §6.1.

Shows the original statute text side-by-side with the drafted summary and its
Flesch-Kincaid grade-level score, and lets an editor edit/approve/reject.
Approval is the ONLY code path in this entire app that sets
human_reviewed = true.

The table has no status column, so a summary's state is read from two columns:

    human_reviewed  reviewed_at   state
    true            set           approved (public)
    false           null          waiting for review
    false           set           rejected

The public API filters on human_reviewed alone, so a rejected row is never
served.
"""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from app.auth import current_reviewer
from app.db import get_db
from app.models import CodeNode, PlainLanguageSummary, StatuteVersion
from app.schemas import SummaryText
from app.services.flesch_kincaid import flesch_kincaid_grade, in_target_band
from app.services.summary_check import compare
from app.web import error_messages, templates

router = APIRouter(prefix="/review/plain-language", tags=["plain-language-review"])

PAGE_SIZE = 100


def summary_state(summary: PlainLanguageSummary) -> str:
    if summary.human_reviewed:
        return "approved"
    return "rejected" if summary.reviewed_at else "waiting"


@router.get("", response_class=HTMLResponse)
def queue(
    request: Request,
    show: Literal["waiting", "rejected", "approved"] = "waiting",
    db: Session = Depends(get_db),
):
    query = (
        select(PlainLanguageSummary, StatuteVersion, CodeNode)
        .join(StatuteVersion, PlainLanguageSummary.statute_version_id == StatuteVersion.id)
        .join(CodeNode, StatuteVersion.code_node_id == CodeNode.id)
        .options(defer(StatuteVersion.raw_text))
        .where(PlainLanguageSummary.human_reviewed.is_(show == "approved"))
    )
    if show == "waiting":
        query = query.where(PlainLanguageSummary.reviewed_at.is_(None)).order_by(PlainLanguageSummary.created_at)
    else:
        query = query.where(PlainLanguageSummary.reviewed_at.is_not(None)).order_by(
            PlainLanguageSummary.reviewed_at.desc()
        )
    rows = db.execute(query.limit(PAGE_SIZE + 1)).all()

    items = []
    for summary, statute, code_node in rows[:PAGE_SIZE]:
        grade = flesch_kincaid_grade(summary.summary_text)
        items.append({"summary": summary, "code_node": code_node, "live_grade": grade, "in_band": in_target_band(grade)})
    return templates.TemplateResponse(
        request, "plain_language_queue.html", {"items": items, "show": show, "more": len(rows) > PAGE_SIZE}
    )


def _detail_page(
    request: Request,
    db: Session,
    summary: PlainLanguageSummary,
    *,
    typed_text: str | None = None,
    errors: list[str] | None = None,
    status_code: int = 200,
):
    statute = db.get(StatuteVersion, summary.statute_version_id)
    text = summary.summary_text if typed_text is None else typed_text
    grade = flesch_kincaid_grade(text)
    added, left_out = compare(text, statute.raw_text)
    return templates.TemplateResponse(
        request,
        "plain_language_detail.html",
        {
            "summary": summary,
            "text": text,
            "state": summary_state(summary),
            "statute": statute,
            "code_node": db.get(CodeNode, statute.code_node_id),
            "live_grade": grade,
            "in_band": in_target_band(grade),
            "numbers_added": added,
            "numbers_left_out": left_out[:20],
            "errors": errors,
        },
        status_code=status_code,
    )


@router.get("/{summary_id}", response_class=HTMLResponse)
def detail(summary_id: UUID, request: Request, db: Session = Depends(get_db)):
    summary = db.get(PlainLanguageSummary, summary_id)
    if summary is None:
        raise HTTPException(404, "That summary does not exist.")
    return _detail_page(request, db, summary)


@router.post("/{summary_id}")
def submit_review(
    summary_id: UUID,
    request: Request,
    summary_text: str = Form(""),
    decision: Literal["approve", "reject", "save_edit"] = Form(...),
    reviewer: str = Depends(current_reviewer),
    db: Session = Depends(get_db),
):
    # Locked so two editors deciding at once cannot both pass the state check.
    summary = db.get(PlainLanguageSummary, summary_id, with_for_update=True)
    if summary is None:
        raise HTTPException(404, "That summary does not exist.")

    # A page left open from before someone else decided must not overrule that
    # decision. Only an approved summary can be withdrawn (rejected) directly;
    # everything else goes back through the queue with save_edit.
    state = summary_state(summary)
    if decision != "save_edit" and state != "waiting" and (state, decision) != ("approved", "reject"):
        return _detail_page(
            request,
            db,
            summary,
            errors=[f"{summary.reviewed_by} already {state} this summary, so nothing was changed. The saved version is shown here."],
            status_code=409,
        )

    if decision != "reject":
        try:
            text = SummaryText(summary_text=summary_text).summary_text
        except ValidationError as exc:
            return _detail_page(
                request, db, summary, typed_text=summary_text, errors=error_messages(exc), status_code=422
            )
        summary.summary_text = text
        summary.reading_grade_level = flesch_kincaid_grade(text)

    # save_edit always lands in the waiting state: edited text never goes out
    # under an earlier approval, and editing a rejected summary reopens it.
    summary.human_reviewed = decision == "approve"
    summary.reviewed_by = reviewer
    summary.reviewed_at = None if decision == "save_edit" else datetime.now(timezone.utc)
    db.commit()

    return RedirectResponse(url="/review/plain-language", status_code=303)
