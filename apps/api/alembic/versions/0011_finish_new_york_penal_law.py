"""finish the New York Penal Law, and take hyphens nobody can see out of headings

1. 0010 left seven empty-looking duplicates. The first loader had read those
   sections twice on 2026-12-24, and its first try, closed the same day with its
   line breaks garbled ("\\n"), still hung on them. A closed text goes when it has
   the same words as the section's text today, and then the duplicates can go,
   with the parts and chapters above them once empty.
2. 400.00 gains the sentence about applicants who cannot stand. It is the only
   other section of the Penal Law that differed from the state's own copy on
   2026-12-26. That copy does not say when the change took effect.
3. Some headings keep the printer's soft hyphens ("em-ployer"). They do not
   show on a screen, but a search for the word misses the heading. The law
   engine now leaves them out too.

On a new database this finds nothing. It is not undone on downgrade.

Revision ID: 0011
Revises: 0010
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UPGRADE = r"""
DO $$
DECLARE
    was     RECORD;
    fresh   TEXT;
    new_id  UUID;
    removed INT;
    source  CONSTANT TEXT := 'ny-senate-penal-law-2026-12-26';
BEGIN
    UPDATE code_node SET heading = replace(replace(heading, U&' \00AD ', ' - '), U&'\00AD', '')
    WHERE strpos(heading, U&'\00AD') > 0;
    UPDATE code_node SET breadcrumb = replace(replace(breadcrumb, U&' \00AD ', ' - '), U&'\00AD', '')
    WHERE strpos(breadcrumb, U&'\00AD') > 0;

    DELETE FROM statute_version t USING code_node o, code_node k, statute_version kv
    WHERE t.code_node_id = o.id AND o.node_type = 'section' AND starts_with(o.citation, 'NY Penal § ')
      AND t.end_date IS NOT NULL
      AND k.jurisdiction_id = o.jurisdiction_id AND k.citation = replace(o.citation, 'NY Penal § ', 'N.Y. Penal Law § ')
      AND kv.code_node_id = k.id AND kv.end_date IS NULL
      AND strpos(lower(regexp_replace(replace(t.raw_text, '\n', ' '), '\W+', '', 'g')),
                 lower(regexp_replace(kv.raw_text, '\W+', '', 'g'))) > 0
      AND NOT EXISTS (SELECT FROM plain_language_summary WHERE statute_version_id = t.id)
      AND NOT EXISTS (SELECT FROM case_statute_impact WHERE statute_version_id = t.id);

    SELECT v.*, n.jurisdiction_id INTO was
    FROM code_node n JOIN statute_version v ON v.code_node_id = n.id AND v.end_date IS NULL
    WHERE n.citation = 'N.Y. Penal Law § 400.00';
    fresh := replace(was.raw_text,
        'a minimum of two hours of a live-fire range training course. The applicant',
        'a minimum of two hours of a live-fire range training course, provided however, if an applicant has a physical '
        'disability that prevents such applicant from being able to stand up or remain standing, and such applicant '
        'provides medical information necessary to verify the existence of such physical disability, such live-fire '
        'range training course and proficiency demonstration requirements may be completed while sitting down. The applicant');
    IF fresh IS DISTINCT FROM was.raw_text THEN
        INSERT INTO law_source (id, name, publisher, is_official, url, license, retrieved_on, currency_note)
        VALUES (source, 'New York Penal Law, NY Senate Open Legislation', 'New York State Senate', FALSE,
                'https://legislation.nysenate.gov/pdf/laws/PEN?full=true', 'Public domain (law is not subject to copyright)',
                '2026-12-26', 'Compared with the state''s own copy on 2026-12-26.')
        ON CONFLICT (id) DO NOTHING;
        UPDATE statute_version SET end_date = '2026-12-26', status = 'amended', end_reason = 'text_changed'
        WHERE id = was.id;
        INSERT INTO statute_version (code_node_id, effective_date, effective_date_basis, status, raw_text,
                                     raw_format, source_hash, source_id)
        VALUES (was.code_node_id, '2026-12-26', 'as_of_copy', 'active', fresh, was.raw_format,
                encode(sha256(convert_to(fresh, 'UTF8')), 'hex'), source)
        RETURNING id INTO new_id;
        -- One more sentence does not change what the section is about.
        UPDATE law_meaning SET statute_version_id = new_id WHERE statute_version_id = was.id;
    END IF;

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
