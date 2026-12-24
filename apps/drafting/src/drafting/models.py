"""Narrow SQLAlchemy mirror of the shared schema contract in docs/mvp-tech-spec.md
§4 and apps/api/app/models/* (the actual source of truth for DDL/migrations).

This mirrors only the three tables this package actually reads/writes
(code_node, statute_version, plain_language_summary) -- not the full schema
apps/review/app/models.py mirrors. Every package in this monorepo that
touches this schema (apps/ingestion/federal's common/ir.py,
apps/ingestion/state's IR classes, apps/review/app/models.py) already
maintains its own independent mirror rather than sharing one, since none of
them are set up as installable dependencies of each other; this follows the
same established convention.

Uses the generic `Uuid` type (not the postgres-dialect-specific `UUID` type)
so these same model classes work against both the real Postgres database
and a local sqlite file in tests -- SQLAlchemy adapts `Uuid` to each
dialect's native type, exactly as apps/review/app/models.py already does.

Deliberately omits ForeignKey() constraints (jurisdiction, parent code_node)
-- this package never creates the real schema (apps/api's migrations own
that) and only needs these three tables creatable standalone for sqlite
test fixtures, without pulling in jurisdiction/code_node's own parent chain.
"""
import uuid
from datetime import date as date_
from datetime import datetime

from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, Text, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class CodeNode(Base):
    __tablename__ = "code_node"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    node_type: Mapped[str] = mapped_column(Text, nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    citation: Mapped[str] = mapped_column(Text, nullable=False)
    heading: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int | None] = mapped_column(Integer)
    source_url: Mapped[str | None] = mapped_column(Text)


class StatuteVersion(Base):
    __tablename__ = "statute_version"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code_node_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    effective_date: Mapped[date_] = mapped_column(Date, nullable=False)
    end_date: Mapped[date_ | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    raw_format: Mapped[str] = mapped_column(Text, nullable=False)
    source_hash: Mapped[str] = mapped_column(Text, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PlainLanguageSummary(Base):
    """HARD RULE (enforced in apps/review/app/routers/plain_language.py and
    apps/api/app/services/statutes.py::get_reviewed_summary, NOT here): only
    human_reviewed = true rows are ever served to end users. This package's
    batch.py NEVER sets human_reviewed = true -- every row it inserts is
    human_reviewed = false, reviewed_by = NULL, reviewed_at = NULL, landing
    in apps/review's existing queue for a human editor to approve."""

    __tablename__ = "plain_language_summary"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    statute_version_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    reading_grade_level: Mapped[float | None] = mapped_column(Numeric)
    model_used: Mapped[str] = mapped_column(Text, nullable=False)
    human_reviewed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reviewed_by: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
