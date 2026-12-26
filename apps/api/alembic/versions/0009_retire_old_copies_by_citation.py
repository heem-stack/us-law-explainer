"""take out the rest of the first loaders' copies, keeping their drafts

0008 removed 55 of New York's 898 old Penal Law sections. It spares any row
that carries a summary, and the other 843 most likely carry drafts that nobody
has reviewed. This moves each unreviewed draft to the law engine's copy of the
same section, when the wording is the same, and then takes the old copy out.
The one old federal part, "1 CFR Part 1", doubles 1 C.F.R. § 1.1 and goes the
same way.

A section stays when the engine has no copy of it, when a draft on it has
nowhere to go, or when it carries a reviewed summary, a court ruling or a
finding. Drafts written for a part or chapter's list of sections have no such
copy; they go with it. On a new database this finds nothing. The deleted rows
do not come back on downgrade.

Revision ID: 0009
Revises: 0008
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UPGRADE = r"""
DO $$
DECLARE
    removed INT;
BEGIN
    CREATE TEMP TABLE old_copy ON COMMIT DROP AS
    SELECT o.*, kept.version_id AS kept_version
    FROM (
        SELECT n.id, n.jurisdiction_id, n.node_type,
               CASE j.name WHEN 'New York' THEN replace(n.citation, 'NY Penal § ', 'N.Y. Penal Law § ')
                           ELSE replace(n.citation, ' CFR ', ' C.F.R. § ') END AS engine_citation
        FROM code_node n JOIN jurisdiction j ON j.id = n.jurisdiction_id
        WHERE (j.name = 'New York' AND starts_with(n.citation, 'NY Penal § '))
           OR (j.name = 'United States' AND n.citation ~ '^\d+ CFR (Part )?[\d.]+$')
    ) o
    LEFT JOIN LATERAL (
        SELECT v.id AS version_id FROM code_node k JOIN statute_version v ON v.code_node_id = k.id AND v.end_date IS NULL
        WHERE lower(k.citation) = lower(o.engine_citation) AND k.jurisdiction_id = o.jurisdiction_id LIMIT 1
    ) kept ON o.node_type = 'section';

    -- The old text repeats the heading before the same words.
    UPDATE plain_language_summary s SET statute_version_id = o.kept_version
    FROM old_copy o JOIN statute_version v ON v.code_node_id = o.id
    JOIN statute_version k ON k.id = o.kept_version
    WHERE s.statute_version_id = v.id AND NOT s.human_reviewed
      AND strpos(lower(regexp_replace(v.raw_text, '\W+', '', 'g')), lower(regexp_replace(k.raw_text, '\W+', '', 'g'))) > 0;

    DELETE FROM old_copy o
    WHERE (o.node_type = 'section' AND o.kept_version IS NULL)
       OR EXISTS (SELECT FROM demographic_impact_annotation WHERE code_node_id = o.id)
       OR EXISTS (SELECT FROM statute_version v JOIN case_statute_impact c ON c.statute_version_id = v.id
                  WHERE v.code_node_id = o.id)
       OR EXISTS (SELECT FROM statute_version v JOIN plain_language_summary s ON s.statute_version_id = v.id
                  WHERE v.code_node_id = o.id AND (s.human_reviewed OR o.node_type = 'section'));

    -- Lowest first. A part's own text goes only once every section in it has.
    LOOP
        CREATE TEMP TABLE leaf ON COMMIT DROP AS
        SELECT o.id FROM old_copy o
        WHERE NOT EXISTS (SELECT FROM code_node WHERE parent_id = o.id)
          AND NOT EXISTS (SELECT FROM citation_edge WHERE o.id IN (from_node_id, to_node_id));
        DELETE FROM plain_language_summary WHERE statute_version_id IN (
            SELECT v.id FROM statute_version v JOIN leaf ON leaf.id = v.code_node_id);
        DELETE FROM law_meaning WHERE statute_version_id IN (
            SELECT v.id FROM statute_version v JOIN leaf ON leaf.id = v.code_node_id);
        DELETE FROM statute_version WHERE code_node_id IN (SELECT id FROM leaf);
        DELETE FROM code_node WHERE id IN (SELECT id FROM leaf);
        GET DIAGNOSTICS removed = ROW_COUNT;
        DELETE FROM old_copy WHERE id IN (SELECT id FROM leaf);
        DROP TABLE leaf;
        EXIT WHEN removed = 0;
    END LOOP;
    DROP TABLE old_copy;
END $$;
"""


def upgrade() -> None:
    op.get_bind().exec_driver_sql(UPGRADE)


def downgrade() -> None:
    pass
