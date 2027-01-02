"""SQLAlchemy models mirroring the shared schema contract in docs/mvp-tech-spec.md §4
and apps/api/app/models/* (the actual source of truth -- apps/api owns this schema's
DDL/migrations).

This file is a read/write contract mirror only -- it must never run migrations against
the shared Postgres database. `seed/seed_data.py` calls `Base.metadata.create_all()`
only against a local sqlite file, for offline development and tests when no Postgres
instance is available; against the real DATABASE_URL this app only ever reads and
writes rows in tables apps/api's own migrations already created.

Uses the generic `Uuid` type (not the postgres-dialect-specific `UUID` apps/api uses
directly) so the same model classes work against both the real Postgres database and
a local sqlite file -- SQLAlchemy adapts `Uuid` to each dialect's native type.
"""
import uuid
from datetime import date as date_
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Jurisdiction(Base):
    __tablename__ = "jurisdiction"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    level: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("jurisdiction.id"))
    abbreviation: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (CheckConstraint("level IN ('federal', 'state')", name="ck_jurisdiction_level"),)


class CodeNode(Base):
    __tablename__ = "code_node"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("jurisdiction.id"), nullable=False)
    node_type: Mapped[str] = mapped_column(Text, nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("code_node.id"))
    citation: Mapped[str] = mapped_column(Text, nullable=False)
    heading: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int | None] = mapped_column(Integer)
    source_url: Mapped[str | None] = mapped_column(Text)


class StatuteVersion(Base):
    __tablename__ = "statute_version"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code_node_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("code_node.id"), nullable=False)
    effective_date: Mapped[date_] = mapped_column(Date, nullable=False)
    end_date: Mapped[date_ | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    raw_format: Mapped[str] = mapped_column(Text, nullable=False)
    source_hash: Mapped[str] = mapped_column(Text, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # embedding, source_id and the effective-date columns are owned by apps/api's ingestion/search services; this
    # app never reads or writes them, so they are intentionally omitted from this mirror.

    __table_args__ = (
        CheckConstraint(
            "status IN ('active','amended','repealed','superseded')", name="ck_statute_version_status"
        ),
    )


class CaseStatuteImpact(Base):
    """Judicial-treatment candidates and verified rows -- see mvp-tech-spec.md §6.2.

    HARD RULE, enforced in app/routers/legal_status.py and mirrored in the public
    API contract: only verification_status = 'human_verified' rows may ever be
    exposed to end users. This review tool is the ONLY place verification_status
    is allowed to change away from 'ai_candidate'.
    """

    __tablename__ = "case_statute_impact"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    statute_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("statute_version.id"), nullable=False
    )
    case_name: Mapped[str] = mapped_column(Text, nullable=False)
    case_citation: Mapped[str] = mapped_column(Text, nullable=False)
    court: Mapped[str] = mapped_column(Text, nullable=False)
    decision_date: Mapped[date_] = mapped_column(Date, nullable=False)
    impact_type: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text)
    courtlistener_id: Mapped[str | None] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(Text, nullable=False, default="ai_candidate")
    reviewed_by: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint(
            "impact_type IN ('struck_down_whole','struck_down_in_part','upheld','narrowed')",
            name="ck_case_statute_impact_type",
        ),
        CheckConstraint(
            "verification_status IN ('ai_candidate','human_verified','rejected')",
            name="ck_case_statute_impact_verification_status",
        ),
    )


class PlainLanguageSummary(Base):
    """Plain-language summary drafts and human-reviewed rows -- see mvp-tech-spec.md §6.1.

    HARD RULE, enforced in app/routers/plain_language.py: only human_reviewed = true
    rows may ever be exposed to end users. This review tool is the ONLY place
    human_reviewed is allowed to flip to true.
    """

    __tablename__ = "plain_language_summary"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    statute_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("statute_version.id"), nullable=False
    )
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    reading_grade_level: Mapped[float | None] = mapped_column(Numeric)
    model_used: Mapped[str] = mapped_column(Text, nullable=False)
    human_reviewed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reviewed_by: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DemographicImpactAnnotation(Base):
    """Curated, hand-entered disparity findings -- see mvp-tech-spec.md §6.3.

    MVP ships NO AI-generated disparity claims. Every row here is entered by
    editorial staff through app/routers/disparity.py, which enforces
    source_name/source_url/source_year/population_studied as required fields
    at the validation layer (not merely optional columns).
    """

    __tablename__ = "demographic_impact_annotation"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code_node_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("code_node.id"))
    dimension: Mapped[str] = mapped_column(Text, nullable=False)
    finding_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_name: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    source_year: Mapped[int] = mapped_column(Integer, nullable=False)
    population_studied: Mapped[str] = mapped_column(Text, nullable=False)
    added_by: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "dimension IN ('race','ethnicity','gender','age','geography')",
            name="ck_demographic_impact_annotation_dimension",
        ),
    )
