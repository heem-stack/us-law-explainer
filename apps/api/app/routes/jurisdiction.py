import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import CodeNode, Jurisdiction
from app.schemas import CodeTreeNodeOut, JurisdictionOut

router = APIRouter(tags=["jurisdiction"])


@router.get("/jurisdictions", response_model=list[JurisdictionOut])
def list_jurisdictions(db: Session = Depends(get_db)) -> list[Jurisdiction]:
    """Flat list of all jurisdictions (federal + states + DC).

    Spec §1.1 ('Browse by jurisdiction': federal + all 50 states + DC) and
    the architecture overview imply a client needs some way to enumerate
    jurisdictions to populate a browse UI; this was previously missing --
    JurisdictionOut was defined but had no route returning it.
    """
    return db.query(Jurisdiction).order_by(Jurisdiction.level.asc(), Jurisdiction.name.asc()).all()


def _build_tree(nodes: list[CodeNode]) -> list[CodeTreeNodeOut]:
    by_id = {
        n.id: CodeTreeNodeOut(
            id=n.id,
            node_type=n.node_type,
            citation=n.citation,
            heading=n.heading,
            sort_order=n.sort_order,
            children=[],
        )
        for n in nodes
    }
    roots: list[CodeTreeNodeOut] = []
    for n in nodes:
        out = by_id[n.id]
        if n.parent_id is not None and n.parent_id in by_id:
            by_id[n.parent_id].children.append(out)
        else:
            roots.append(out)

    def sort_key(node: CodeTreeNodeOut):
        return (node.sort_order if node.sort_order is not None else 0,)

    def sort_recursive(node_list: list[CodeTreeNodeOut]) -> None:
        node_list.sort(key=sort_key)
        for node in node_list:
            sort_recursive(node.children)

    sort_recursive(roots)
    return roots


@router.get("/jurisdiction/{jurisdiction_id}/code", response_model=list[CodeTreeNodeOut])
def get_jurisdiction_code_tree(
    jurisdiction_id: uuid.UUID, db: Session = Depends(get_db)
) -> list[CodeTreeNodeOut]:
    jurisdiction = db.get(Jurisdiction, jurisdiction_id)
    if jurisdiction is None:
        raise HTTPException(status_code=404, detail="Jurisdiction not found")

    nodes = (
        db.query(CodeNode)
        .filter(CodeNode.jurisdiction_id == jurisdiction_id)
        .order_by(CodeNode.sort_order.asc().nullslast())
        .all()
    )
    return _build_tree(nodes)
