"""delete the made-up sample laws that scripts/seed.py once put in production

Seed rows are recognised by marks real data never has: a source_hash starting
"fakehash-", added_by "editorial-staff-seed", and the made-up source
"seed-example-edition". A law that has since been ingested for real keeps its
real text; only the seeded version goes. A seeded version that carries someone's
real review work is left alone.

On a new database this finds nothing. seed.py runs after the migrations and
refuses shared databases, so local sample data is not affected.

There is no way back: downgrade leaves the rows deleted.

Revision ID: 0005
Revises: 0004
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UPGRADE = r"""
DO $$
DECLARE
    seeded  UUID[];  -- versions to delete
    emptied UUID[];  -- the laws they belonged to
    parents UUID[];
BEGIN
    DELETE FROM demographic_impact_annotation WHERE added_by = 'editorial-staff-seed';

    SELECT array_agg(v.id), array_agg(DISTINCT v.code_node_id) INTO seeded, emptied
    FROM statute_version v
    WHERE starts_with(v.source_hash, 'fakehash-')
      AND NOT EXISTS (
          SELECT FROM (
              SELECT statute_version_id, reviewed_by FROM plain_language_summary
              UNION ALL
              SELECT statute_version_id, reviewed_by FROM case_statute_impact
          ) attached
          WHERE attached.statute_version_id = v.id
            AND attached.reviewed_by NOT IN ('editor-jane-doe', 'legal-editor-sam-lee')
      );

    DELETE FROM plain_language_summary WHERE statute_version_id = ANY(seeded);
    DELETE FROM case_statute_impact WHERE statute_version_id = ANY(seeded);
    DELETE FROM statute_version WHERE id = ANY(seeded);

    -- The one seeded citation link joins two seeded laws and is not real.
    DELETE FROM citation_edge WHERE from_node_id = ANY(emptied) AND to_node_id = ANY(emptied);

    -- Code entries left with nothing in them, then their parents, and so on up.
    WHILE cardinality(emptied) > 0 LOOP
        WITH gone AS (
            DELETE FROM code_node n
            WHERE n.id = ANY(emptied)
              AND NOT EXISTS (SELECT FROM statute_version WHERE code_node_id = n.id)
              AND NOT EXISTS (SELECT FROM code_node WHERE parent_id = n.id)
              AND NOT EXISTS (SELECT FROM demographic_impact_annotation WHERE code_node_id = n.id)
              AND NOT EXISTS (SELECT FROM citation_edge WHERE n.id IN (from_node_id, to_node_id))
            RETURNING n.parent_id
        )
        SELECT array_agg(DISTINCT parent_id) FILTER (WHERE parent_id IS NOT NULL) INTO parents FROM gone;
        emptied := parents;
    END LOOP;

    DELETE FROM law_coverage WHERE source_id = 'seed-example-edition';
    DELETE FROM law_source s
    WHERE s.id = 'seed-example-edition' AND NOT EXISTS (SELECT FROM statute_version WHERE source_id = s.id);
END $$;
"""


def upgrade() -> None:
    op.get_bind().exec_driver_sql(UPGRADE)


def downgrade() -> None:
    pass
