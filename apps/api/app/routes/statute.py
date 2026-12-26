import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import CodeNode, StatuteVersion
from app.schemas import StatuteDetailOut, StatuteHistoryEntryOut, StatuteVersionSummaryOut
from app.services.in_force import stated_dates
from app.services.statutes import (
    get_ancestors,
    get_current_statute_version,
    get_demographic_annotations,
    get_related_laws,
    get_reviewed_summary,
    get_same_citation,
    get_verified_judicial_treatment,
    get_version_history,
    status_today,
)

router = APIRouter(tags=["statute"])


@router.get("/statute/{code_node_id}", response_model=StatuteDetailOut)
def get_statute(
    code_node_id: uuid.UUID,
    version: uuid.UUID | None = Query(None, description="An earlier version's id, from /history"),
    db: Session = Depends(get_db),
) -> StatuteDetailOut:
    """One node of a code. A title or chapter has no text of its own, so it
    comes back with current_version null rather than as a 404: it is a real
    page, and its contents are at /jurisdiction/:id/code?parent=."""
    code_node = db.get(CodeNode, code_node_id)
    if code_node is None:
        raise HTTPException(status_code=404, detail="Statute not found")

    current = get_current_statute_version(db, code_node_id)
    shown = current
    if version is not None:
        shown = db.get(StatuteVersion, version)
        if shown is None or shown.code_node_id != code_node_id:
            raise HTTPException(status_code=404, detail="No such version of this statute")

    # Enforcement happens inside these service calls, not here -- see
    # app/services/statutes.py docstring.
    shown_ids = {shown.id} if shown else set()
    stated = stated_dates(code_node.heading, shown.raw_text) if shown else None
    return StatuteDetailOut(
        id=code_node.id,
        code_node=code_node,
        jurisdiction=code_node.jurisdiction,
        ancestors=get_ancestors(db, code_node),
        current_version=shown
        and StatuteVersionSummaryOut.model_validate(shown).model_copy(
            update={"status": status_today(shown), "stated_start": stated.starts, "stated_end": stated.ends}
        ),
        is_current=current is None or shown is current,
        plain_language_summary=get_reviewed_summary(db, shown.id) if shown else None,
        judicial_treatment=get_verified_judicial_treatment(db, [code_node_id], shown_ids)[code_node_id],
        demographic_impact_annotations=get_demographic_annotations(db, code_node_id),
        related_laws=get_related_laws(db, code_node, shown.raw_text if shown else ""),
        same_citation=get_same_citation(db, code_node),
    )


@router.get("/statute/{code_node_id}/history", response_model=list[StatuteHistoryEntryOut])
def get_statute_history(code_node_id: uuid.UUID, db: Session = Depends(get_db)) -> list[StatuteHistoryEntryOut]:
    code_node = db.get(CodeNode, code_node_id)
    if code_node is None:
        raise HTTPException(status_code=404, detail="Statute not found")

    return get_version_history(db, code_node_id)
