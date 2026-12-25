"""search by meaning: 64 bytes a section

`law_meaning` holds the sign of each of a section's 512 numbers from the free
model in app/meaning_model. scripts/build_meaning.py fills it after each load;
until then search works as before, on words alone. It has no foreign keys, so
that loading laws is not slowed: search joins it to `law_search`, and the
script deletes rows that no longer match one.

Revision ID: 0007
Revises: 0006
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """CREATE TABLE law_meaning (
               jurisdiction_id UUID NOT NULL,
               statute_version_id UUID NOT NULL,
               signs BIT(512) NOT NULL,
               PRIMARY KEY (jurisdiction_id, statute_version_id)
           )"""
    )


def downgrade() -> None:
    op.execute("DROP TABLE law_meaning")
