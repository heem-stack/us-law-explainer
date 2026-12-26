"""take out the first loaders' copies that 0008 left behind

0008 looked for rows with no `source_identifier`. In production it removed
none of New York's first copy, so those rows must carry one. This goes by
the citation instead: only the first loaders wrote "NY Penal § 125.25" and
"1 CFR 1.1"; the law engine writes "N.Y. Penal Law § 125.25" and
"1 C.F.R. § 1.1".

A section goes only when the engine's copy of that same section is there, and
never when it carries a summary, a court ruling or a finding. Then the parts
and titles that emptied go. On a new database this finds nothing. The deleted
rows do not come back on downgrade.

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
    SELECT n.id, n.jurisdiction_id, n.node_type,
           CASE j.name WHEN 'New York' THEN replace(n.citation, 'NY Penal § ', 'N.Y. Penal Law § ')
                       ELSE replace(n.citation, ' CFR ', ' C.F.R. § ') END AS engine_citation
    FROM code_node n JOIN jurisdiction j ON j.id = n.jurisdiction_id
    WHERE (j.name = 'New York' AND starts_with(n.citation, 'NY Penal § '))
       OR (j.name = 'United States' AND n.citation ~ '^\d+ CFR (Part )?[\d.]+$');

    DELETE FROM old_copy o
    WHERE (o.node_type = 'section' AND NOT EXISTS (
              SELECT FROM code_node kept JOIN statute_version v ON v.code_node_id = kept.id AND v.end_date IS NULL
              WHERE lower(kept.citation) = lower(o.engine_citation) AND kept.jurisdiction_id = o.jurisdiction_id))
       OR EXISTS (SELECT FROM demographic_impact_annotation WHERE code_node_id = o.id)
       OR EXISTS (SELECT FROM statute_version v JOIN case_statute_impact c ON c.statute_version_id = v.id
                  WHERE v.code_node_id = o.id)
       OR EXISTS (SELECT FROM statute_version v JOIN plain_language_summary s ON s.statute_version_id = v.id
                  WHERE v.code_node_id = o.id);

    -- Lowest first. A part's own text goes only once every section in it has.
    LOOP
        CREATE TEMP TABLE leaf ON COMMIT DROP AS
        SELECT o.id FROM old_copy o
        WHERE NOT EXISTS (SELECT FROM code_node WHERE parent_id = o.id)
          AND NOT EXISTS (SELECT FROM citation_edge WHERE o.id IN (from_node_id, to_node_id));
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
