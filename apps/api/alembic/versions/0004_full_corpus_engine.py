"""full-corpus engine: provenance, coverage ledger, stable ids, scalable search

Everything here exists because the schema was sized for a few thousand rows
and the full corpus (all state codes + U.S. Code + CFR) is over two million:

* `law_source` / `statute_version.source_id`: which published source each text
  came from, whether that source is official, and the credit it requires.
* `statute_version.effective_date_basis`: most states publish no per-section
  effective date. `effective_date` is NOT NULL, so rows without one carry the
  copy date; this column says so, and nothing may present a copy date as the
  day a law took effect.
* `law_coverage`: one row per jurisdiction and body of law, including the ones
  we do NOT have, so coverage is measured instead of claimed.
* `code_node.source_identifier`: a stable per-source key. `(jurisdiction_id,
  citation)` is not unique in real codes (California alone has 721 sections
  that legitimately share a citation, e.g. two operative versions).
* `law_search`: one small row per *current* section, with heading and
  chapter names weighted above body text. Kept in step by triggers, so every
  writer (engine, older loaders, review tools) is covered. It replaces
  `statute_version.search_tsv`, which indexed superseded versions and no
  headings, and doubled the storage of every text ever stored.

Revision ID: 0004
Revises: 0003
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UPGRADE = r"""
CREATE EXTENSION IF NOT EXISTS btree_gin;

CREATE TABLE law_source (
    id            TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    publisher     TEXT NOT NULL,
    is_official   BOOLEAN NOT NULL,
    url           TEXT NOT NULL,
    license       TEXT NOT NULL,
    attribution   TEXT,
    retrieved_on  DATE,
    currency_note TEXT
);

CREATE TABLE law_coverage (
    jurisdiction_code TEXT NOT NULL,
    jurisdiction_name TEXT NOT NULL,
    corpus            TEXT NOT NULL CONSTRAINT ck_law_coverage_corpus
                      CHECK (corpus IN ('constitution', 'statutes', 'regulations')),
    status            TEXT NOT NULL CONSTRAINT ck_law_coverage_status
                      CHECK (status IN ('complete', 'partial', 'missing')),
    source_id         TEXT REFERENCES law_source(id),
    expected_sections INTEGER,
    loaded_sections   INTEGER NOT NULL DEFAULT 0,
    hash_verified     INTEGER NOT NULL DEFAULT 0,
    known_gaps        TEXT,
    official_url      TEXT,
    as_of             DATE,
    checked_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (jurisdiction_code, corpus)
);

ALTER TABLE code_node
    ADD COLUMN source_identifier TEXT,
    ADD COLUMN section_number    TEXT,
    ADD COLUMN breadcrumb        TEXT;
CREATE UNIQUE INDEX uq_code_node_source_identifier
    ON code_node (jurisdiction_id, source_identifier) WHERE source_identifier IS NOT NULL;
CREATE INDEX idx_code_node_citation_lower ON code_node (lower(citation));
CREATE INDEX idx_code_node_section_number
    ON code_node (lower(section_number), jurisdiction_id) WHERE section_number IS NOT NULL;
CREATE INDEX idx_code_node_heading_tsv ON code_node
    USING gin (to_tsvector('english', coalesce(heading, '')));

ALTER TABLE statute_version
    ADD COLUMN source_id TEXT REFERENCES law_source(id),
    ADD COLUMN effective_date_basis TEXT NOT NULL DEFAULT 'as_of_copy'
        CONSTRAINT ck_statute_version_effective_date_basis
        CHECK (effective_date_basis IN ('source', 'as_of_copy')),
    ADD COLUMN end_reason TEXT CONSTRAINT ck_statute_version_end_reason
        CHECK (end_reason IN ('text_changed', 'status_changed', 'absent_from_source'));
-- The New York API adapter is the one existing loader that stored a real
-- per-section date (activeDate); the federal loaders stored a release date.
UPDATE statute_version SET effective_date_basis = 'source' WHERE raw_format = 'state_xml';

CREATE INDEX idx_statute_version_current ON statute_version (code_node_id) WHERE end_date IS NULL;
CREATE INDEX idx_plain_language_summary_tsv ON plain_language_summary
    USING gin (to_tsvector('english', summary_text)) WHERE human_reviewed;

CREATE TABLE law_search (
    code_node_id       UUID PRIMARY KEY REFERENCES code_node(id) ON DELETE CASCADE,
    statute_version_id UUID NOT NULL REFERENCES statute_version(id) ON DELETE CASCADE,
    jurisdiction_id    UUID NOT NULL REFERENCES jurisdiction(id),
    tsv                TSVECTOR NOT NULL
);

-- A tsvector may not exceed 1 MB, and a handful of real sections (fee tables,
-- tax schedules) are larger than that. Index their first 200,000 characters
-- instead of failing the load; the full text is still stored and shown.
CREATE FUNCTION law_tsv(p_citation TEXT, p_heading TEXT, p_breadcrumb TEXT, p_text TEXT)
RETURNS TSVECTOR LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE AS $$
DECLARE
    head TSVECTOR := setweight(to_tsvector('english', coalesce(p_heading, '')), 'A')
                  || setweight(to_tsvector('english', coalesce(p_breadcrumb, '') || ' ' || coalesce(p_citation, '')), 'B');
BEGIN
    RETURN head || setweight(to_tsvector('english', p_text), 'D');
EXCEPTION WHEN program_limit_exceeded THEN
    RETURN head || setweight(strip(to_tsvector('english', left(p_text, 200000))), 'D');
END $$;

CREATE FUNCTION law_search_sync_version() RETURNS trigger LANGUAGE plpgsql AS $$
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
CREATE TRIGGER law_search_on_insert AFTER INSERT ON statute_version
    REFERENCING NEW TABLE AS changed FOR EACH STATEMENT EXECUTE FUNCTION law_search_sync_version();
CREATE TRIGGER law_search_on_update AFTER UPDATE ON statute_version
    REFERENCING NEW TABLE AS changed FOR EACH STATEMENT EXECUTE FUNCTION law_search_sync_version();

CREATE FUNCTION law_search_sync_node() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    UPDATE law_search ls
    SET tsv = law_tsv(NEW.citation, NEW.heading, NEW.breadcrumb, v.raw_text)
    FROM statute_version v
    WHERE ls.code_node_id = NEW.id AND v.id = ls.statute_version_id;
    RETURN NULL;
END $$;
CREATE TRIGGER law_search_on_node_update AFTER UPDATE ON code_node FOR EACH ROW
    WHEN ((OLD.citation, OLD.heading, OLD.breadcrumb) IS DISTINCT FROM (NEW.citation, NEW.heading, NEW.breadcrumb))
    EXECUTE FUNCTION law_search_sync_node();

INSERT INTO law_search (code_node_id, statute_version_id, jurisdiction_id, tsv)
SELECT DISTINCT ON (v.code_node_id) v.code_node_id, v.id, n.jurisdiction_id,
       law_tsv(n.citation, n.heading, n.breadcrumb, v.raw_text)
FROM statute_version v JOIN code_node n ON n.id = v.code_node_id
WHERE v.end_date IS NULL
ORDER BY v.code_node_id, v.effective_date DESC;

-- One multicolumn GIN serves both "everywhere" and "in this jurisdiction".
CREATE INDEX idx_law_search_jurisdiction_tsv ON law_search USING gin (jurisdiction_id, tsv);
CREATE INDEX idx_law_search_version ON law_search (statute_version_id);

DROP INDEX idx_statute_tsv;
ALTER TABLE statute_version DROP COLUMN search_tsv;
"""

DOWNGRADE = r"""
DROP TRIGGER law_search_on_insert ON statute_version;
DROP TRIGGER law_search_on_update ON statute_version;
DROP TRIGGER law_search_on_node_update ON code_node;
DROP FUNCTION law_search_sync_version();
DROP FUNCTION law_search_sync_node();
DROP TABLE law_search;
DROP FUNCTION law_tsv(TEXT, TEXT, TEXT, TEXT);
DROP INDEX idx_plain_language_summary_tsv;
DROP INDEX idx_statute_version_current;
ALTER TABLE statute_version DROP COLUMN source_id, DROP COLUMN effective_date_basis, DROP COLUMN end_reason;
ALTER TABLE statute_version ADD COLUMN search_tsv TSVECTOR
    GENERATED ALWAYS AS (to_tsvector('english', raw_text)) STORED;
CREATE INDEX idx_statute_tsv ON statute_version USING gin (search_tsv);
DROP INDEX idx_code_node_heading_tsv;
ALTER TABLE code_node DROP COLUMN source_identifier, DROP COLUMN section_number, DROP COLUMN breadcrumb;
DROP INDEX idx_code_node_citation_lower;
DROP TABLE law_coverage;
DROP TABLE law_source;
"""


def upgrade() -> None:
    op.get_bind().exec_driver_sql(UPGRADE)


def downgrade() -> None:
    op.get_bind().exec_driver_sql(DOWNGRADE)
