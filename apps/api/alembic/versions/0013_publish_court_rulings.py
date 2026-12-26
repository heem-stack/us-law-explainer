"""publish well-known court rulings, each with a plain-words explanation

Rulings by the U.S. Supreme Court on laws that are still printed in the codes we
hold. The list came from the "Table of Laws Held Unconstitutional" in the
government's Constitution Annotated (2022) and, for later years, the Court's own
opinions. The text is in alembic/data/rulings_0013.json.

A ruling goes only to a law that still has the words the Court ruled on
("words"), so a law that has since been rewritten is left alone. A ruling an
editor already entered for the same law is not added twice.

Revision ID: 0013
Revises: 0012
"""
import json
from pathlib import Path
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

RULINGS = Path(__file__).parents[1] / "data" / "rulings_0013.json"
REVIEWER = "site owner"
NOTE = "Migration 0013"

INSERT = sa.text(r"""
    INSERT INTO case_statute_impact
        (statute_version_id, case_name, case_citation, court, decision_date, impact_type, explanation,
         verification_status, reviewed_by, reviewed_at, notes)
    SELECT v.id, :case_name, :case_citation, :court, CAST(:decision_date AS date), :impact_type, :explanation,
           'human_verified', :reviewer, now(), :note
    FROM code_node n JOIN statute_version v ON v.code_node_id = n.id AND v.end_date IS NULL
    WHERE lower(n.citation) COLLATE "C" = lower(:citation) AND n.node_type = 'section'
      AND (CAST(:words AS text) IS NULL
           OR strpos(replace(regexp_replace(v.raw_text, '\s+', ' ', 'g'), chr(173), ''), :words) > 0)
      AND NOT EXISTS (
          SELECT FROM case_statute_impact i
          WHERE i.statute_version_id = v.id AND lower(i.case_citation) = lower(:case_citation))
""")


def publish(connection: sa.Connection, rulings: list[dict]) -> None:
    for ruling in rulings:
        shared = {key: value for key, value in ruling.items() if key != "laws"}
        for law in ruling["laws"]:
            connection.execute(INSERT, {**shared, **law, "reviewer": REVIEWER, "note": NOTE})


def upgrade() -> None:
    op.add_column("case_statute_impact", sa.Column("explanation", sa.Text(), nullable=True))
    publish(op.get_bind(), json.loads(RULINGS.read_text("utf-8")))


def downgrade() -> None:
    op.get_bind().execute(sa.text("DELETE FROM case_statute_impact WHERE notes = :note"), {"note": NOTE})
    op.drop_column("case_statute_impact", "explanation")
