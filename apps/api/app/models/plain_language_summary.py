import uuid

from sqlalchemy import Boolean, ForeignKey, Numeric, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db import Base


class PlainLanguageSummary(Base):
    __tablename__ = "plain_language_summary"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    statute_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("statute_version.id"), nullable=False
    )
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    reading_grade_level: Mapped[float | None] = mapped_column(Numeric, nullable=True)
    model_used: Mapped[str] = mapped_column(Text, nullable=False)
    human_reviewed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    reviewed_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[object | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[object] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())

    statute_version: Mapped["StatuteVersion"] = relationship(back_populates="summaries")
