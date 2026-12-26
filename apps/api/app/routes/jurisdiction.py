import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, exists, select
from sqlalchemy.orm import Session, aliased

from app.db import get_db
from app.models import CodeNode, Jurisdiction
from app.schemas import CodeTreeNodeOut, JurisdictionListOut, JurisdictionOut

router = APIRouter(tags=["jurisdiction"])

# The whole-tree form exists for small codes only. Above this it would build
# hundreds of thousands of objects for one request.
FULL_TREE_MAX_NODES = 5000


@router.get("/jurisdictions", response_model=list[JurisdictionListOut])
def list_jurisdictions(db: Session = Depends(get_db)) -> list[JurisdictionListOut]:
    """Flat list of all jurisdictions, each saying whether any law is loaded."""
    # Every body of law has a top. Asking for one uses the index; asking for any
    # row at all made Postgres read the whole table, seconds on every search.
    has_laws = exists(
        select(CodeNode.id).where(CodeNode.jurisdiction_id == Jurisdiction.id, CodeNode.parent_id.is_(None))
    )
    rows = db.query(Jurisdiction, has_laws).order_by(Jurisdiction.level.asc(), Jurisdiction.name.asc()).all()
    return [
        JurisdictionListOut(**JurisdictionOut.model_validate(j).model_dump(), has_laws=loaded) for j, loaded in rows
    ]


def _node_out(n: CodeNode, has_children: bool) -> CodeTreeNodeOut:
    return CodeTreeNodeOut(
        id=n.id,
        node_type=n.node_type,
        citation=n.citation,
        heading=n.heading,
        sort_order=n.sort_order,
        has_children=has_children,
    )


def _build_tree(nodes: list[CodeNode]) -> list[CodeTreeNodeOut]:
    """`nodes` arrive already sorted, so children keep that order."""
    by_id = {n.id: _node_out(n, has_children=False) for n in nodes}
    roots: list[CodeTreeNodeOut] = []
    for n in nodes:
        parent = by_id.get(n.parent_id) if n.parent_id else None
        if parent is None:
            roots.append(by_id[n.id])
        else:
            parent.children.append(by_id[n.id])
            parent.has_children = True
    return roots


@router.get("/jurisdiction/{jurisdiction_id}/code", response_model=list[CodeTreeNodeOut])
def get_jurisdiction_code_tree(
    jurisdiction_id: uuid.UUID,
    depth: int | None = Query(None, ge=1, le=1, description="1: one level only, with has_children set"),
    parent: uuid.UUID | None = Query(None, description="List this node's children (one level)"),
    limit: int = Query(200, ge=1, le=501, description="One-level form only"),
    offset: int = Query(0, ge=0, description="One-level form only"),
    db: Session = Depends(get_db),
) -> list[CodeTreeNodeOut]:
    """The code's structure: one level at a time with `depth=1` or `parent`,
    or the whole nested tree when neither is given."""
    if db.get(Jurisdiction, jurisdiction_id) is None:
        raise HTTPException(status_code=404, detail="Jurisdiction not found")

    # Each body of law numbers its own titles: the constitution first, then
    # laws, then regulations.
    body = case((CodeNode.source_identifier.like("const:%"), 0), (CodeNode.source_identifier.like("cfr:%"), 2), else_=1)
    query = (
        db.query(CodeNode)
        .filter(CodeNode.jurisdiction_id == jurisdiction_id)
        .order_by(body, CodeNode.sort_order.asc().nullslast(), CodeNode.citation, CodeNode.id)
    )

    if parent is None and depth is None:
        nodes = query.limit(FULL_TREE_MAX_NODES + 1).all()
        if len(nodes) > FULL_TREE_MAX_NODES:
            raise HTTPException(status_code=422, detail="This code is too large to return whole; use depth=1")
        return _build_tree(nodes)

    child = aliased(CodeNode)
    has_children = exists(select(child.id).where(child.parent_id == CodeNode.id))
    level = CodeNode.parent_id == parent if parent else CodeNode.parent_id.is_(None)
    rows = query.add_columns(has_children).filter(level).offset(offset).limit(limit).all()
    return [_node_out(n, bool(c)) for n, c in rows]
