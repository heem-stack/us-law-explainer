"""index jurisdiction.parent_id

The referencing side of a foreign key is never auto-indexed by Postgres
(only the target side gets one via its unique/PK constraint); left
unindexed, parent-lookup traversal of the jurisdiction tree forces a
sequential scan. Caught in a design-review pass -- see apps/api/README.md.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-23

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("idx_jurisdiction_parent", "jurisdiction", ["parent_id"])


def downgrade() -> None:
    op.drop_index("idx_jurisdiction_parent", table_name="jurisdiction")
