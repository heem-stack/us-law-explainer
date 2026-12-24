"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-23

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

EMBEDDING_DIM = 1536


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "jurisdiction",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("level", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("jurisdiction.id"), nullable=True),
        sa.Column("abbreviation", sa.Text(), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()")),
        sa.CheckConstraint("level IN ('federal', 'state')", name="ck_jurisdiction_level"),
    )

    op.create_table(
        "code_node",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("jurisdiction_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("jurisdiction.id"), nullable=False),
        sa.Column("node_type", sa.Text(), nullable=False),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("code_node.id"), nullable=True),
        sa.Column("citation", sa.Text(), nullable=False),
        sa.Column("heading", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
    )
    op.create_index("idx_code_node_jurisdiction", "code_node", ["jurisdiction_id"])
    op.create_index("idx_code_node_parent", "code_node", ["parent_id"])

    op.create_table(
        "statute_version",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("code_node_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("code_node.id"), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("raw_format", sa.Text(), nullable=False),
        sa.Column("source_hash", sa.Text(), nullable=False),
        sa.Column("ingested_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()")),
        sa.Column(
            "search_tsv",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('english', raw_text)", persisted=True),
            nullable=True,
        ),
        sa.Column("embedding", Vector(EMBEDDING_DIM), nullable=True),
        sa.CheckConstraint(
            "status IN ('active', 'amended', 'repealed', 'superseded')",
            name="ck_statute_version_status",
        ),
    )
    op.create_index("idx_statute_tsv", "statute_version", ["search_tsv"], postgresql_using="gin")
    op.create_index(
        "idx_statute_embedding",
        "statute_version",
        ["embedding"],
        postgresql_using="ivfflat",
        postgresql_with={"lists": 100},
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index("idx_statute_version_code_node", "statute_version", ["code_node_id"])

    op.create_table(
        "case_statute_impact",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "statute_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("statute_version.id"),
            nullable=False,
        ),
        sa.Column("case_name", sa.Text(), nullable=False),
        sa.Column("case_citation", sa.Text(), nullable=False),
        sa.Column("court", sa.Text(), nullable=False),
        sa.Column("decision_date", sa.Date(), nullable=False),
        sa.Column("impact_type", sa.Text(), nullable=False),
        sa.Column("courtlistener_id", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.Text(), nullable=False, server_default="ai_candidate"),
        sa.Column("reviewed_by", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "impact_type IN ('struck_down_whole', 'struck_down_in_part', 'upheld', 'narrowed')",
            name="ck_case_statute_impact_type",
        ),
        sa.CheckConstraint(
            "verification_status IN ('ai_candidate', 'human_verified', 'rejected')",
            name="ck_case_statute_impact_verification_status",
        ),
    )
    op.create_index(
        "idx_case_statute_impact_statute_version", "case_statute_impact", ["statute_version_id"]
    )
    op.create_index(
        "idx_case_statute_impact_verification_status", "case_statute_impact", ["verification_status"]
    )

    op.create_table(
        "plain_language_summary",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "statute_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("statute_version.id"),
            nullable=False,
        ),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("reading_grade_level", sa.Numeric(), nullable=True),
        sa.Column("model_used", sa.Text(), nullable=False),
        sa.Column("human_reviewed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("reviewed_by", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index(
        "idx_plain_language_summary_statute_version", "plain_language_summary", ["statute_version_id"]
    )
    op.create_index(
        "idx_plain_language_summary_human_reviewed", "plain_language_summary", ["human_reviewed"]
    )

    op.create_table(
        "demographic_impact_annotation",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("code_node_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("code_node.id"), nullable=True),
        sa.Column("dimension", sa.Text(), nullable=False),
        sa.Column("finding_text", sa.Text(), nullable=False),
        sa.Column("source_name", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("source_year", sa.Integer(), nullable=False),
        sa.Column("population_studied", sa.Text(), nullable=True),
        sa.Column("added_by", sa.Text(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()")),
        sa.CheckConstraint(
            "dimension IN ('race', 'ethnicity', 'gender', 'age', 'geography')",
            name="ck_demographic_impact_annotation_dimension",
        ),
    )
    op.create_index(
        "idx_demographic_impact_annotation_code_node", "demographic_impact_annotation", ["code_node_id"]
    )

    op.create_table(
        "citation_edge",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("from_node_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("code_node.id"), nullable=False),
        sa.Column("to_node_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("code_node.id"), nullable=False),
        sa.Column("edge_type", sa.Text(), nullable=False),
    )
    op.create_index("idx_citation_edge_from", "citation_edge", ["from_node_id"])
    op.create_index("idx_citation_edge_to", "citation_edge", ["to_node_id"])


def downgrade() -> None:
    op.drop_table("citation_edge")
    op.drop_table("demographic_impact_annotation")
    op.drop_table("plain_language_summary")
    op.drop_table("case_statute_impact")
    op.drop_table("statute_version")
    op.drop_table("code_node")
    op.drop_table("jurisdiction")
    op.execute("DROP EXTENSION IF EXISTS vector")
    op.execute("DROP EXTENSION IF EXISTS pgcrypto")
