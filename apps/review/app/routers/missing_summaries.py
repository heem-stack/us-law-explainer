"""Laws with no plain-language summary yet -- mvp-tech-spec.md §6.1.

An editor writes a summary by hand or asks for an AI draft. Either way the row
is created with human_reviewed = false and waits in the plain-language queue;
nothing on these pages can publish.

The corpus has well over a million statute versions, so the list never counts
them and reads one page at a time, continuing after the last row shown rather
than using OFFSET.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy import exists, func, or_, select, tuple_
from sqlalchemy.orm import Session

from app.auth import current_reviewer
from app.db import get_db
from app.models import CodeNode, Jurisdiction, PlainLanguageSummary, StatuteVersion
from app.schemas import SummaryText
from app.services.citations import normalize
from app.services.flesch_kincaid import flesch_kincaid_grade
from app.services.llm_drafting import DraftingError, draft_plain_language_summary, drafting_available
from app.web import error_messages, templates

router = APIRouter(prefix="/review/missing-summaries", tags=["missing-summaries"])

PAGE_SIZE = 25
HAND_WRITTEN = "hand-written"

# Waiting or approved. A rejected summary does not count: that law needs a new one.
_USABLE = or_(PlainLanguageSummary.human_reviewed.is_(True), PlainLanguageSummary.reviewed_at.is_(None))


@router.get("", response_class=HTMLResponse)
def list_laws(request: Request, q: str = "", after: UUID | None = None, db: Session = Depends(get_db)):
    query = (
        select(StatuteVersion.id, CodeNode.citation, CodeNode.heading, Jurisdiction.name.label("jurisdiction"))
        .join(CodeNode, StatuteVersion.code_node_id == CodeNode.id)
        .join(Jurisdiction, CodeNode.jurisdiction_id == Jurisdiction.id)
        .where(StatuteVersion.end_date.is_(None))
        .where(~exists().where(PlainLanguageSummary.statute_version_id == StatuteVersion.id, _USABLE))
    )

    search = " ".join(q.split())
    if search:
        citation = func.lower(CodeNode.citation)
        query = query.where(
            or_(
                citation.startswith(search.lower(), autoescape=True),
                citation.startswith(normalize(search).lower(), autoescape=True),
                func.lower(CodeNode.heading).contains(search.lower(), autoescape=True),
            )
        ).order_by(CodeNode.citation, StatuteVersion.id)
        if after:
            last_citation = db.scalar(
                select(CodeNode.citation)
                .join(StatuteVersion, StatuteVersion.code_node_id == CodeNode.id)
                .where(StatuteVersion.id == after)
            )
            if last_citation is not None:
                query = query.where(
                    tuple_(CodeNode.citation, StatuteVersion.id) > tuple_(last_citation, after)
                )
    else:
        # Primary-key order, so the database can stop after one page.
        query = query.order_by(StatuteVersion.id)
        if after:
            query = query.where(StatuteVersion.id > after)

    rows = db.execute(query.limit(PAGE_SIZE + 1)).all()
    return templates.TemplateResponse(
        request,
        "missing_summaries_list.html",
        {
            "laws": rows[:PAGE_SIZE],
            "q": search,
            "after": after,
            "next_after": rows[PAGE_SIZE - 1].id if len(rows) > PAGE_SIZE else None,
        },
    )


def _usable_summary_id(db: Session, statute_version_id: UUID) -> UUID | None:
    return db.scalar(
        select(PlainLanguageSummary.id)
        .where(PlainLanguageSummary.statute_version_id == statute_version_id, _USABLE)
        .limit(1)
    )


def _write_page(
    request: Request,
    db: Session,
    statute_version_id: UUID,
    *,
    text: str = "",
    errors: list[str] | None = None,
    status_code: int = 200,
):
    statute = db.get(StatuteVersion, statute_version_id)
    if statute is None:
        raise HTTPException(404, "That law does not exist.")
    return templates.TemplateResponse(
        request,
        "missing_summaries_write.html",
        {
            "statute": statute,
            "code_node": db.get(CodeNode, statute.code_node_id),
            "existing_id": _usable_summary_id(db, statute_version_id),
            "can_draft": drafting_available(),
            "text": text,
            "errors": errors,
        },
        status_code=status_code,
    )


def _save_for_review(db: Session, statute_version_id: UUID, text: str, model_used: str, reviewer: str):
    summary = PlainLanguageSummary(
        statute_version_id=statute_version_id,
        summary_text=text,
        reading_grade_level=flesch_kincaid_grade(text),
        model_used=model_used,
        human_reviewed=False,
        # Who created it. reviewed_at stays empty, which is what "waiting" means.
        reviewed_by=reviewer,
    )
    db.add(summary)
    db.commit()
    return RedirectResponse(url=f"/review/plain-language/{summary.id}", status_code=303)


@router.get("/{statute_version_id}", response_class=HTMLResponse)
def write_form(statute_version_id: UUID, request: Request, db: Session = Depends(get_db)):
    return _write_page(request, db, statute_version_id)


@router.post("/{statute_version_id}/write")
def write_summary(
    statute_version_id: UUID,
    request: Request,
    summary_text: str = Form(""),
    reviewer: str = Depends(current_reviewer),
    db: Session = Depends(get_db),
):
    if db.get(StatuteVersion, statute_version_id) is None:
        raise HTTPException(404, "That law does not exist.")
    if _usable_summary_id(db, statute_version_id):
        return _write_page(request, db, statute_version_id, text=summary_text, status_code=409)
    try:
        text = SummaryText(summary_text=summary_text).summary_text
    except ValidationError as exc:
        return _write_page(
            request, db, statute_version_id, text=summary_text, errors=error_messages(exc), status_code=422
        )
    return _save_for_review(db, statute_version_id, text, HAND_WRITTEN, reviewer)


@router.post("/{statute_version_id}/draft")
def draft_summary(
    statute_version_id: UUID,
    request: Request,
    summary_text: str = Form(""),
    reviewer: str = Depends(current_reviewer),
    db: Session = Depends(get_db),
):
    statute = db.get(StatuteVersion, statute_version_id)
    if statute is None:
        raise HTTPException(404, "That law does not exist.")
    if _usable_summary_id(db, statute_version_id):
        return _write_page(request, db, statute_version_id, text=summary_text, status_code=409)

    node = db.get(CodeNode, statute.code_node_id)
    raw_text, citation, heading = statute.raw_text, node.citation, node.heading
    db.rollback()  # do not hold a database transaction open while the model writes
    try:
        draft = draft_plain_language_summary(raw_text, citation=citation, heading=heading or "")
    except DraftingError as exc:
        return _write_page(
            request, db, statute_version_id, text=summary_text, errors=[str(exc)], status_code=502
        )

    # Someone may have added a summary, or pressed the button twice, meanwhile.
    if _usable_summary_id(db, statute_version_id):
        return _write_page(request, db, statute_version_id, text=summary_text, status_code=409)
    return _save_for_review(db, statute_version_id, draft.text, draft.model, reviewer)
