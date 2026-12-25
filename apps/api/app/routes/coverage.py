from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import LawCoverage, LawSource

router = APIRouter(tags=["coverage"])


class CoverageItemOut(BaseModel):
    jurisdiction_code: str
    jurisdiction_name: str
    corpus: str
    status: str
    loaded_sections: int
    expected_sections: int | None
    known_gaps: str | None
    official_url: str | None
    as_of: date | None
    source_name: str | None
    source_is_official: bool | None
    attribution: str | None


class CoverageOut(BaseModel):
    total: int
    complete: int
    partial: int
    missing: int
    loaded_sections: int
    items: list[CoverageItemOut]


@router.get("/coverage", response_model=CoverageOut)
def coverage(db: Session = Depends(get_db)) -> CoverageOut:
    """What law this service holds and, just as plainly, what it does not."""
    rows = (
        db.query(LawCoverage, LawSource)
        .outerjoin(LawSource, LawSource.id == LawCoverage.source_id)
        .order_by(LawCoverage.jurisdiction_name, LawCoverage.corpus)
        .all()
    )
    items = [
        CoverageItemOut(
            jurisdiction_code=c.jurisdiction_code, jurisdiction_name=c.jurisdiction_name, corpus=c.corpus,
            status=c.status, loaded_sections=c.loaded_sections, expected_sections=c.expected_sections,
            known_gaps=c.known_gaps, official_url=c.official_url, as_of=c.as_of,
            source_name=s.name if s else None, source_is_official=s.is_official if s else None,
            attribution=s.attribution if s else None,
        )
        for c, s in rows
    ]
    count = {status: sum(i.status == status for i in items) for status in ("complete", "partial", "missing")}
    return CoverageOut(total=len(items), loaded_sections=sum(i.loaded_sections for i in items), items=items, **count)
