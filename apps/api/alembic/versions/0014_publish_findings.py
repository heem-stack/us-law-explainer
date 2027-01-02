"""publish the first documented differences, each linked to its law

Every finding restates a named, published source; none is written from a
model's own knowledge, and the site's owner approves the wording. A law that is
not held is skipped. The text is in alembic/data/findings_0014.json.

Revision ID: 0014
Revises: 0013
"""
import json
from pathlib import Path
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FINDINGS = Path(__file__).parents[1] / "data" / "findings_0014.json"

INSERT = sa.text("""
    INSERT INTO demographic_impact_annotation
        (code_node_id, dimension, finding_text, source_name, source_url, source_year, population_studied, added_by)
    SELECT n.id, :dimension, :finding_text, :source_name, :source_url, :source_year, :population_studied, :added_by
    FROM code_node n
    WHERE lower(n.citation) COLLATE "C" = lower(:citation) AND n.node_type = 'section'
      AND NOT EXISTS (SELECT FROM demographic_impact_annotation d
                      WHERE d.code_node_id = n.id AND d.finding_text = :finding_text)
""")


def publish(connection: sa.Connection, findings: list[dict]) -> None:
    for finding in findings:
        connection.execute(INSERT, finding)


def upgrade() -> None:
    publish(op.get_bind(), json.loads(FINDINGS.read_text("utf-8")))


def downgrade() -> None:
    texts = [f["finding_text"] for f in json.loads(FINDINGS.read_text("utf-8"))]
    op.get_bind().execute(
        sa.text("DELETE FROM demographic_impact_annotation WHERE finding_text = ANY(:texts)"), {"texts": texts}
    )
