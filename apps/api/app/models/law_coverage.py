from sqlalchemy import Date, ForeignKey, Integer, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db import Base


class LawCoverage(Base):
    """One body of law of one jurisdiction, including those we do not hold.
    Written by apps/ingestion/engine; values are checked in migration 0004."""

    __tablename__ = "law_coverage"

    jurisdiction_code: Mapped[str] = mapped_column(Text, primary_key=True)
    corpus: Mapped[str] = mapped_column(Text, primary_key=True)
    jurisdiction_name: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[str | None] = mapped_column(Text, ForeignKey("law_source.id"), nullable=True)
    expected_sections: Mapped[int | None] = mapped_column(Integer, nullable=True)
    loaded_sections: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    hash_verified: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    known_gaps: Mapped[str | None] = mapped_column(Text, nullable=True)
    official_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    as_of: Mapped[object | None] = mapped_column(Date, nullable=True)
    checked_at: Mapped[object] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
