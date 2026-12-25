"""search headings on their own, and laws that have not started yet

* `law_search.head`: heading, chapter names and citation without the body.
  Measured on the full corpus (2.1 million sections), the heading step had to
  read each match's whole-text vector from disk to check where a word stood;
  "burglary" took seconds. This vector is about a tenth of the size and gives
  headings a ranking of their own, so a section *named* "Burglary" comes before
  long sections that mention it.
* A version that has not taken effect no longer hides the one in force: search
  now picks the same version the statute page does.
* `idx_code_node_heading_tsv` goes: nothing reads it.

Revision ID: 0006
Revises: 0005
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UPGRADE = r"""
CREATE FUNCTION law_head(p_citation TEXT, p_heading TEXT, p_breadcrumb TEXT)
RETURNS TSVECTOR LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
    SELECT setweight(to_tsvector('english', coalesce(p_heading, '')), 'A')
        || setweight(to_tsvector('english', coalesce(p_breadcrumb, '') || ' ' || coalesce(p_citation, '')), 'B')
$$;

-- Rebuilding this index afterwards is many times faster than updating it row by row.
DROP INDEX idx_law_search_jurisdiction_tsv;
ALTER TABLE law_search ADD COLUMN head TSVECTOR;
UPDATE law_search ls SET head = law_head(n.citation, n.heading, n.breadcrumb)
FROM code_node n WHERE n.id = ls.code_node_id;
ALTER TABLE law_search ALTER COLUMN head SET NOT NULL;
CREATE INDEX idx_law_search_jurisdiction_tsv ON law_search USING gin (jurisdiction_id, tsv);
CREATE INDEX idx_law_search_jurisdiction_head ON law_search USING gin (jurisdiction_id, head);
DROP INDEX idx_code_node_heading_tsv;
-- Byte order, so it serves "starts with 29 c.f.r. § 1910." as well as equality.
DROP INDEX idx_code_node_citation_lower;
CREATE INDEX idx_code_node_citation_lower ON code_node (lower(citation) COLLATE "C");

CREATE OR REPLACE FUNCTION law_search_sync_version() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        DELETE FROM law_search ls USING changed c
        WHERE ls.statute_version_id = c.id AND c.end_date IS NOT NULL;
    END IF;
    INSERT INTO law_search (code_node_id, statute_version_id, jurisdiction_id, head, tsv)
    SELECT DISTINCT ON (v.code_node_id)
           v.code_node_id, v.id, n.jurisdiction_id,
           law_head(n.citation, n.heading, n.breadcrumb),
           law_tsv(n.citation, n.heading, n.breadcrumb, v.raw_text)
    FROM statute_version v JOIN code_node n ON n.id = v.code_node_id
    WHERE v.code_node_id IN (SELECT code_node_id FROM changed) AND v.end_date IS NULL
    ORDER BY v.code_node_id, (v.effective_date <= current_date) DESC, v.effective_date DESC
    ON CONFLICT (code_node_id) DO UPDATE
        SET statute_version_id = excluded.statute_version_id, head = excluded.head, tsv = excluded.tsv;
    RETURN NULL;
END $$;

CREATE OR REPLACE FUNCTION law_search_sync_node() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    UPDATE law_search ls
    SET head = law_head(NEW.citation, NEW.heading, NEW.breadcrumb),
        tsv = law_tsv(NEW.citation, NEW.heading, NEW.breadcrumb, v.raw_text)
    FROM statute_version v
    WHERE ls.code_node_id = NEW.id AND v.id = ls.statute_version_id;
    RETURN NULL;
END $$;
"""

DOWNGRADE = r"""
CREATE OR REPLACE FUNCTION law_search_sync_version() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        DELETE FROM law_search ls USING changed c
        WHERE ls.statute_version_id = c.id AND c.end_date IS NOT NULL;
    END IF;
    INSERT INTO law_search (code_node_id, statute_version_id, jurisdiction_id, tsv)
    SELECT DISTINCT ON (c.code_node_id)
           c.code_node_id, c.id, n.jurisdiction_id,
           law_tsv(n.citation, n.heading, n.breadcrumb, c.raw_text)
    FROM changed c JOIN code_node n ON n.id = c.code_node_id
    WHERE c.end_date IS NULL
    ORDER BY c.code_node_id, c.effective_date DESC
    ON CONFLICT (code_node_id) DO UPDATE
        SET statute_version_id = excluded.statute_version_id, tsv = excluded.tsv;
    RETURN NULL;
END $$;
CREATE OR REPLACE FUNCTION law_search_sync_node() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    UPDATE law_search ls
    SET tsv = law_tsv(NEW.citation, NEW.heading, NEW.breadcrumb, v.raw_text)
    FROM statute_version v
    WHERE ls.code_node_id = NEW.id AND v.id = ls.statute_version_id;
    RETURN NULL;
END $$;
ALTER TABLE law_search DROP COLUMN head;
DROP FUNCTION law_head(TEXT, TEXT, TEXT);
DROP INDEX idx_code_node_citation_lower;
CREATE INDEX idx_code_node_citation_lower ON code_node (lower(citation));
CREATE INDEX idx_code_node_heading_tsv ON code_node
    USING gin (to_tsvector('english', coalesce(heading, '')));
"""


def upgrade() -> None:
    op.get_bind().exec_driver_sql(UPGRADE)


def downgrade() -> None:
    op.get_bind().exec_driver_sql(DOWNGRADE)
