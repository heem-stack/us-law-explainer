import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db import Base


class Jurisdiction(Base):
    __tablename__ = "jurisdiction"
    __table_args__ = (
        CheckConstraint("level IN ('federal', 'state')", name="ck_jurisdiction_level"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    level: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("jurisdiction.id"), nullable=True)
    abbreviation: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[object] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())

    parent: Mapped["Jurisdiction | None"] = relationship(remote_side="Jurisdiction.id")
    code_nodes: Mapped[list["CodeNode"]] = relationship(back_populates="jurisdiction")
