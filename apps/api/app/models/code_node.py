import uuid

from sqlalchemy import ForeignKey, Integer, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db import Base


class CodeNode(Base):
    __tablename__ = "code_node"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("jurisdiction.id"), nullable=False)
    node_type: Mapped[str] = mapped_column(Text, nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("code_node.id"), nullable=True)
    citation: Mapped[str] = mapped_column(Text, nullable=False)
    heading: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Stable key within the jurisdiction, across releases of the source.
    source_identifier: Mapped[str | None] = mapped_column(Text, nullable=True)
    section_number: Mapped[str | None] = mapped_column(Text, nullable=True)
    breadcrumb: Mapped[str | None] = mapped_column(Text, nullable=True)

    jurisdiction: Mapped["Jurisdiction"] = relationship(back_populates="code_nodes")
    parent: Mapped["CodeNode | None"] = relationship(remote_side="CodeNode.id")
    statute_versions: Mapped[list["StatuteVersion"]] = relationship(back_populates="code_node")
