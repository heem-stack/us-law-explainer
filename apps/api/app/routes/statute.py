import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import CodeNode
from app.schemas import StatuteDetailOut, StatuteHistoryEntryOut
from app.services.statutes import (
    get_current_statute_version,
    get_demographic_annotations,
    get_reviewed_summary,
    get_verified_judicial_treatment,
    get_version_history,
)

router = APIRouter(tags=["statute"])


@router.get("/statute/{code_node_id}", response_model=StatuteDetailOut)
def get_statute(code_node_id: uuid.UUID, db: Session = Depends(get_db)) -> StatuteDetailOut:
    code_node = db.get(CodeNode, code_node_id)
    if code_node is None:
        raise HTTPException(status_code=404, detail="Statute not found")

    current_version = get_current_statute_version(db, code_node_id)
    if current_version is None:
        raise HTTPException(status_code=404, detail="No statute version found for this code node")

    # Enforcement happens inside these service calls, not here -- see
    # app/services/statutes.py docstring.
    summary = get_reviewed_summary(db, current_version.id)
    judicial_treatment = get_verified_judicial_treatment(db, current_version.id)
    demographic_annotations = get_demographic_annotations(db, code_node_id)

    return StatuteDetailOut(
        id=code_node.id,
        code_node=code_node,
        current_version=current_version,
        plain_language_summary=summary,
        judicial_treatment=judicial_treatment,
        demographic_impact_annotations=demographic_annotations,
    )


@router.get("/statute/{code_node_id}/history", response_model=list[StatuteHistoryEntryOut])
def get_statute_history(code_node_id: uuid.UUID, db: Session = Depends(get_db)) -> list[StatuteHistoryEntryOut]:
    code_node = db.get(CodeNode, code_node_id)
    if code_node is None:
        raise HTTPException(status_code=404, detail="Statute not found")

    return get_version_history(db, code_node_id)
