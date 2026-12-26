import uuid

from sqlalchemy import CheckConstraint, Date, ForeignKey, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db import Base


class CaseStatuteImpact(Base):
    __tablename__ = "case_statute_impact"
    __table_args__ = (
        CheckConstraint(
            "impact_type IN ('struck_down_whole', 'struck_down_in_part', 'upheld', 'narrowed')",
            name="ck_case_statute_impact_type",
        ),
        CheckConstraint(
            "verification_status IN ('ai_candidate', 'human_verified', 'rejected')",
            name="ck_case_statute_impact_verification_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    statute_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("statute_version.id"), nullable=False
    )
    case_name: Mapped[str] = mapped_column(Text, nullable=False)
    case_citation: Mapped[str] = mapped_column(Text, nullable=False)
    court: Mapped[str] = mapped_column(Text, nullable=False)
    decision_date: Mapped[object] = mapped_column(Date, nullable=False)
    impact_type: Mapped[str] = mapped_column(Text, nullable=False)
    # Shown to readers: which part of the law, and what the ruling means for them.
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    courtlistener_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(Text, nullable=False, server_default="ai_candidate")
    reviewed_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[object | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    statute_version: Mapped["StatuteVersion"] = relationship(back_populates="impacts")
