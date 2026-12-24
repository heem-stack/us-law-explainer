import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import SearchResponseOut, SearchResultOut
from app.services.search import hybrid_search

router = APIRouter(tags=["search"])


@router.get("/search", response_model=SearchResponseOut)
def search(
    q: str = Query(..., min_length=1, description="Natural-language or citation query"),
    limit: int = Query(20, ge=1, le=100),
    # alias="jurisdiction" to match apps/web's real API client
    # (lib/api/real-client.ts sends `?jurisdiction=<uuid>`), not a guessed
    # name -- a mismatched param name is silently dropped by FastAPI
    # (unknown query params are ignored, not errored) exactly like the bug
    # this fixes, so it has to match the real caller's contract exactly.
    jurisdiction_id: uuid.UUID | None = Query(
        None, alias="jurisdiction", description="Restrict results to this jurisdiction"
    ),
    db: Session = Depends(get_db),
) -> SearchResponseOut:
    raw_results = hybrid_search(db, q, limit=limit, jurisdiction_id=jurisdiction_id)
    results = [
        SearchResultOut(
            statute_version_id=r["statute_version_id"],
            code_node=r["code_node"],
            citation=r["citation"],
            heading=r["heading"],
            snippet=r["snippet"],
            plain_language_summary=r["plain_language_summary"],
            score=r["score"],
        )
        for r in raw_results
    ]
    return SearchResponseOut(query=q, results=results)
