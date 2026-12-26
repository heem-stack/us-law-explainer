"""take out what the first loaders left behind, and name federal titles apart

1. New York's Penal Law is in production twice. The first loader called it
   "NY Penal § 155.25"; the law engine loaded all of New York again as
   "N.Y. Penal Law § 155.25" and could not tell they were the same. Searches
   showed each section twice. The first copy goes, but only when the second is
   there, and never a row that carries a summary, a court ruling or a finding.
2. The first loaders' own titles and parts ("1 CFR Part 1") are empty now that
   their sections moved under the engine's. Empty ones go.
3. "Title 18" of the U.S. Code and "Title 18" of the federal regulations had
   the same name in the list of federal law. They become "18 U.S.C." and
   "18 C.F.R."; the law engine now writes them that way too.
4. The coverage page said we hold all of Hawaii's laws. Every chapter there
   that is numbered by article (431:10C-104) is missing from our source, and
   Kentucky lacks its three-part ones (304.39-110). The page now says so.

On a new database this finds nothing. The rows it deletes do not come back on
downgrade.

Revision ID: 0008
Revises: 0007
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UPGRADE = r"""
DO $$
DECLARE
    doomed  UUID[];
    removed INT;
BEGIN
    SELECT array_agg(n.id) INTO doomed
    FROM code_node n
    JOIN jurisdiction j ON j.id = n.jurisdiction_id AND j.name = 'New York'
    WHERE n.source_identifier IS NULL AND starts_with(n.citation, 'NY Penal § ')
      AND EXISTS (SELECT FROM code_node kept WHERE starts_with(kept.source_identifier, 'NY:PEN:')
                    AND kept.jurisdiction_id = n.jurisdiction_id)
      AND NOT EXISTS (SELECT FROM demographic_impact_annotation WHERE code_node_id = n.id)
      AND NOT EXISTS (SELECT FROM statute_version v JOIN case_statute_impact c ON c.statute_version_id = v.id
                      WHERE v.code_node_id = n.id)
      AND NOT EXISTS (SELECT FROM statute_version v JOIN plain_language_summary s ON s.statute_version_id = v.id
                      WHERE v.code_node_id = n.id);
    DELETE FROM citation_edge WHERE from_node_id = ANY(doomed) AND to_node_id = ANY(doomed);
    DELETE FROM statute_version WHERE code_node_id = ANY(doomed);

    -- Lowest first, then the titles and parts that emptied.
    LOOP
        DELETE FROM code_node n
        WHERE n.source_identifier IS NULL
          AND n.jurisdiction_id IN (SELECT id FROM jurisdiction WHERE name IN ('New York', 'United States'))
          AND NOT EXISTS (SELECT FROM statute_version WHERE code_node_id = n.id)
          AND NOT EXISTS (SELECT FROM code_node WHERE parent_id = n.id)
          AND NOT EXISTS (SELECT FROM demographic_impact_annotation WHERE code_node_id = n.id)
          AND NOT EXISTS (SELECT FROM citation_edge WHERE n.id IN (from_node_id, to_node_id));
        GET DIAGNOSTICS removed = ROW_COUNT;
        EXIT WHEN removed = 0;
    END LOOP;

    UPDATE code_node
    SET citation = regexp_replace(citation, '› Title (\w+)$',
                                  CASE WHEN starts_with(source_identifier, 'usc:') THEN '› \1 U.S.C.' ELSE '› \1 C.F.R.' END)
    WHERE parent_id IS NULL AND citation ~ '^United States › Title \w+$'
      AND (starts_with(source_identifier, 'usc:') OR starts_with(source_identifier, 'cfr:'));

    -- As in the law engine's catalog.json, which a reload writes here.
    UPDATE law_coverage SET status = 'partial', known_gaps = gaps
    FROM (VALUES
        ('HI', 'Chapters numbered by article are missing from our source: 412 (banks), 431 (insurance, including car insurance), 432 (benefit societies), 490 (commercial code) and 560 (wills and estates). Title and chapter names are not available from the source.'),
        ('KY', 'Chapters with three-part section numbers are missing from our source: 14A and 271B (businesses), 154 (economic development), 224 (environment), 286 (banks), 304 (insurance), 355 (commercial code) and 386B (trusts). Sections with conflicting, conditional, table or image versions are held back.')
    ) AS missing (code, gaps)
    WHERE jurisdiction_code = code AND corpus = 'statutes' AND status <> 'missing';
END $$;
"""

DOWNGRADE = r"""
UPDATE code_node SET citation = regexp_replace(citation, '› (\w+) (U\.S\.C\.|C\.F\.R\.)$', '› Title \1')
WHERE parent_id IS NULL AND citation ~ '^United States › \w+ (U\.S\.C\.|C\.F\.R\.)$'
"""


def upgrade() -> None:
    op.get_bind().exec_driver_sql(UPGRADE)


def downgrade() -> None:
    op.get_bind().exec_driver_sql(DOWNGRADE)
