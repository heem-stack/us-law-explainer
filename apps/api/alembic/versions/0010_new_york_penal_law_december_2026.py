"""give seven New York Penal Law sections their current text, once

0009 left 178.00, 230.05, 230.06, 230.11, 230.32, 230.33 and 240.30 in place
twice, because their words differ. The state's own copy, read on 2026-12-26,
shows why: the first loader's copy has the words in force since 2026-12-18, and
the law engine's copy, collected on 2026-11-28, has the ones before. The
newer text moves onto the engine's section, with its drafts, and the older text
stays there as history. What is left of the first copy is an
empty row, which goes, and so do the parts and chapters above it once empty,
with any draft written for their lists of sections.

A step is skipped when the text it expects is not there, so on a new database
this does nothing. It is not undone on downgrade.

Revision ID: 0010
Revises: 0009
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UPGRADE = r"""
DO $$
DECLARE
    pair    RECORD;
    removed INT;
    source  CONSTANT TEXT := 'ny-senate-penal-law-2026-12-26';
BEGIN
    IF NOT EXISTS (SELECT FROM code_node WHERE starts_with(source_identifier, 'NY:PEN:')) THEN
        RETURN;
    END IF;
    INSERT INTO law_source (id, name, publisher, is_official, url, license, retrieved_on, currency_note)
    VALUES (source, 'New York Penal Law, NY Senate Open Legislation', 'New York State Senate', FALSE,
            'https://legislation.nysenate.gov/pdf/laws/PEN?full=true', 'Public domain (law is not subject to copyright)',
            '2026-12-26', 'Compared with the state''s own copy on 2026-12-26.')
    ON CONFLICT (id) DO NOTHING;

    FOR pair IN
        SELECT o.id AS old_node, ov.id AS version_id, ov.effective_date, k.id AS node, kv.id AS replaced,
               -- The old text opens with its number and heading, and breaks its lines.
               btrim(regexp_replace(regexp_replace(regexp_replace(
                   ov.raw_text,
                   '^§ \S+\s+' || regexp_replace(regexp_replace(k.heading, '([^\w\s])', '\\\1', 'g'), '\s+', '\\s+', 'g') || '\.?\s+',
                   ''), '\n(?! )', ' ', 'g'), '\n +', E'\n', 'g')) AS words
        FROM code_node o
        JOIN statute_version ov ON ov.code_node_id = o.id AND ov.end_date IS NULL
        JOIN code_node k ON k.jurisdiction_id = o.jurisdiction_id
             AND k.citation = replace(o.citation, 'NY Penal § ', 'N.Y. Penal Law § ')
        JOIN statute_version kv ON kv.code_node_id = k.id AND kv.end_date IS NULL
        WHERE o.node_type = 'section' AND ov.effective_date > kv.effective_date
          AND o.citation IN ('NY Penal § 178.00', 'NY Penal § 230.05', 'NY Penal § 230.06', 'NY Penal § 230.11',
                             'NY Penal § 230.32', 'NY Penal § 230.33', 'NY Penal § 240.30')
    LOOP
        DELETE FROM law_search WHERE code_node_id = pair.old_node;
        DELETE FROM law_meaning WHERE statute_version_id = pair.replaced;
        UPDATE statute_version SET end_date = pair.effective_date, status = 'amended', end_reason = 'text_changed'
        WHERE id = pair.replaced;
        UPDATE statute_version SET code_node_id = pair.node, raw_text = pair.words, source_id = source,
               source_hash = encode(sha256(convert_to(pair.words, 'UTF8')), 'hex')
        WHERE id = pair.version_id;
    END LOOP;

    -- What is left of the first copy: sections without text, then whatever that empties.
    LOOP
        CREATE TEMP TABLE leaf ON COMMIT DROP AS
        SELECT n.id FROM code_node n JOIN jurisdiction j ON j.id = n.jurisdiction_id
        WHERE j.name = 'New York' AND starts_with(n.citation, 'NY Penal § ')
          AND NOT EXISTS (SELECT FROM code_node WHERE parent_id = n.id)
          AND NOT EXISTS (SELECT FROM citation_edge WHERE n.id IN (from_node_id, to_node_id))
          AND NOT EXISTS (SELECT FROM demographic_impact_annotation WHERE code_node_id = n.id)
          AND NOT EXISTS (SELECT FROM statute_version v WHERE v.code_node_id = n.id AND (
                n.node_type = 'section'
                OR EXISTS (SELECT FROM case_statute_impact WHERE statute_version_id = v.id)
                OR EXISTS (SELECT FROM plain_language_summary WHERE statute_version_id = v.id AND human_reviewed)));
        DELETE FROM plain_language_summary WHERE statute_version_id IN (
            SELECT v.id FROM statute_version v JOIN leaf ON leaf.id = v.code_node_id);
        DELETE FROM law_meaning WHERE statute_version_id IN (
            SELECT v.id FROM statute_version v JOIN leaf ON leaf.id = v.code_node_id);
        DELETE FROM statute_version WHERE code_node_id IN (SELECT id FROM leaf);
        DELETE FROM code_node WHERE id IN (SELECT id FROM leaf);
        GET DIAGNOSTICS removed = ROW_COUNT;
        DROP TABLE leaf;
        EXIT WHEN removed = 0;
    END LOOP;
END $$;
"""


def upgrade() -> None:
    op.get_bind().exec_driver_sql(UPGRADE)


def downgrade() -> None:
    pass
