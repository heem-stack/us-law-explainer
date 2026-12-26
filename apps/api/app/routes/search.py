import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import SearchResponseOut, SearchResultOut
from app.services import spelling
from app.services.query import parse
from app.services.search import hybrid_search, places_by_name
from app.services.statutes import get_verified_judicial_treatment
from app.services.topics import TOPIC_QUERIES

router = APIRouter(tags=["search"])


@router.get("/search", response_model=SearchResponseOut)
def search(
    q: str | None = Query(None, min_length=1, max_length=300, description="Natural-language or citation query"),
    topic: str | None = Query(None, description=f"Instead of q: one of {', '.join(TOPIC_QUERIES)}"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=200),
    # alias="jurisdiction" to match apps/web's client. FastAPI silently drops
    # unknown query params, so a mismatched name would turn the filter off.
    jurisdiction_id: uuid.UUID | None = Query(
        None, alias="jurisdiction", description="Restrict results to this jurisdiction"
    ),
    db: Session = Depends(get_db),
) -> SearchResponseOut:
    if (q is None) == (topic is None):
        raise HTTPException(status_code=422, detail="Pass either q or topic")
    if topic is not None and topic not in TOPIC_QUERIES:
        raise HTTPException(status_code=422, detail="Unknown topic")
    query = spelling.mend(db, q) if q is not None else TOPIC_QUERIES[topic]

    names = places_by_name(db)
    # One extra row says whether there is another page.
    hits = hybrid_search(db, query, limit=limit + 1, jurisdiction_id=jurisdiction_id, offset=offset, names=names)
    page = hits[:limit]

    version_ids = {r["statute_version_id"] for r in page}
    node_ids = [r["code_node"].id for r in page]
    treatment = get_verified_judicial_treatment(db, node_ids, version_ids)

    return SearchResponseOut(
        query=q or topic,
        searched_for=query if q is not None and query != q else None,
        named_place=parse(query, list(names)).jurisdiction if q is not None else None,
        results=[
            SearchResultOut(
                **r,
                judicial_treatment=treatment[r["code_node"].id],
            )
            for r in page
        ],
        has_more=len(hits) > limit,
    )
