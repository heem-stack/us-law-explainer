import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, Date, ForeignKey, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.config import settings
from app.db import Base


class StatuteVersion(Base):
    __tablename__ = "statute_version"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'amended', 'repealed', 'superseded')",
            name="ck_statute_version_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    code_node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("code_node.id"), nullable=False)
    effective_date: Mapped[object] = mapped_column(Date, nullable=False)
    end_date: Mapped[object | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    raw_format: Mapped[str] = mapped_column(Text, nullable=False)
    source_hash: Mapped[str] = mapped_column(Text, nullable=False)
    ingested_at: Mapped[object] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    source_id: Mapped[str | None] = mapped_column(Text, ForeignKey("law_source.id"), nullable=True)
    # 'source' or 'as_of_copy' (checked in migration 0004). The second means
    # effective_date is only the day the text was copied, because
    # the source states no date. Never show it as the day a law took effect.
    effective_date_basis: Mapped[str] = mapped_column(Text, nullable=False, server_default="as_of_copy")
    end_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding: Mapped[object | None] = mapped_column(Vector(settings.embedding_dim), nullable=True)

    code_node: Mapped["CodeNode"] = relationship(back_populates="statute_versions")
    impacts: Mapped[list["CaseStatuteImpact"]] = relationship(back_populates="statute_version")
    source: Mapped["LawSource | None"] = relationship()
    summaries: Mapped[list["PlainLanguageSummary"]] = relationship(back_populates="statute_version")
