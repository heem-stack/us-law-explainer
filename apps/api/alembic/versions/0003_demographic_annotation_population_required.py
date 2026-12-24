"""make demographic_impact_annotation.population_studied required

Tech spec §6.3: "Every record requires source_name, source_url,
source_year, and population_studied -- the UI renders these fields
adjacent to the finding, never detached from it." The column was
nullable, contradicting both the spec and a service-layer comment that
incorrectly claimed this was already enforced. Caught in a design-review
pass -- see apps/api/README.md.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-23

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "demographic_impact_annotation",
        "population_studied",
        existing_type=sa.Text(),
        nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "demographic_impact_annotation",
        "population_studied",
        existing_type=sa.Text(),
        nullable=True,
    )
