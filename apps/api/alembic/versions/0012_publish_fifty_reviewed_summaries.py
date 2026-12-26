"""publish the first 50 plain-language summaries

A free model (Gemma 4) drafted them, each was then compared with its law and
corrected, and the site's owner approved all 50 for publication on 2026-12-26.
The text is in alembic/data/summaries_0012.json.

A summary goes only to a law whose words are the ones it was checked against
(compared without regard to spacing), so a law that has changed since is left
without one. A law that already has a reviewed summary keeps it.

Revision ID: 0012
Revises: 0011
"""
import json
from pathlib import Path
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SUMMARIES = Path(__file__).parents[1] / "data" / "summaries_0012.json"
MODEL = "gemma-4-12b, corrected against the law"
REVIEWER = "site owner"
REVIEWED = "2026-12-26 13:25:35+00"

INSERT = sa.text(r"""
    INSERT INTO plain_language_summary
        (statute_version_id, summary_text, reading_grade_level, model_used, human_reviewed, reviewed_by, reviewed_at)
    SELECT v.id, :text, :grade, :model, true, :reviewer, CAST(:reviewed AS timestamptz)
    FROM code_node n JOIN statute_version v ON v.code_node_id = n.id AND v.end_date IS NULL
    WHERE n.citation = :citation AND n.node_type = 'section'
      AND md5(btrim(regexp_replace(v.raw_text, '\s+', ' ', 'g'))) = :law_md5
      AND NOT EXISTS (SELECT FROM plain_language_summary s WHERE s.statute_version_id = v.id AND s.human_reviewed)
""")


def publish(connection: sa.Connection, rows: list[dict]) -> None:
    for row in rows:
        connection.execute(INSERT, {**row, "model": MODEL, "reviewer": REVIEWER, "reviewed": REVIEWED})


def upgrade() -> None:
    publish(op.get_bind(), json.loads(SUMMARIES.read_text("utf-8")))


def downgrade() -> None:
    op.get_bind().execute(
        sa.text("DELETE FROM plain_language_summary WHERE model_used = :model AND reviewed_at = CAST(:reviewed AS timestamptz)"),
        {"model": MODEL, "reviewed": REVIEWED},
    )
