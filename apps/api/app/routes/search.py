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
    db: Session = Depends(get_db),
) -> SearchResponseOut:
    raw_results = hybrid_search(db, q, limit=limit)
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
