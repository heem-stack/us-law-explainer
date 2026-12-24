"""Writes normalized IR into the real, live Postgres database (Neon) that
`apps/api` serves from — the production counterpart to `schema_writer.py`'s
SQLite mirror, which remains the offline/test backend (see its own
docstring and this pipeline's tests).

Same find-or-create jurisdiction pattern as `schema_writer.py` (confirmed
correct against live data: the seeded federal jurisdiction row, id
a61aff89-6cd7-46a3-a79a-3a7a0f4fa155, is found by (level, name) and reused).

**Dedup key difference from `schema_writer.py`:** the SQLite mirror added
its own `code_node.source_identifier` column (plus a `UNIQUE
(jurisdiction_id, source_identifier)` constraint) to recognize "have I seen
this node before," since it started from an empty database with no other
source of truth. The real, deployed `code_node` table
(`apps/api/app/models/code_node.py`) has neither — it was built and
migrated independently, and retrofitting a new column onto the live schema
is out of scope for an ingestion-side writer. So this module dedups
code_node by `(jurisdiction_id, citation)` instead, verified against live
data before writing this: zero existing duplicate `(jurisdiction_id,
citation)` pairs across all 8 seeded code_node rows, and the two named
seeded statutes (18 U.S.C. § 1001, 42 U.S.C. § 1983) use the exact same
citation format this pipeline's own USLM parser produces — so the natural
key holds in practice, not just in theory.

Transactions: `write_document` wraps the whole call in one transaction
(commit only at the end, rollback on any exception) so a partial failure
never leaves a mix of new nodes and no corresponding versions, or similar
inconsistent states, visible on the live site.
"""

from __future__ import annotations

import os
import uuid

import psycopg2
import psycopg2.extensions

from federal_ingestion.common.ir import IRCodeNode, IRDocument, IRJurisdiction, IRStatuteVersion


class MissingDatabaseUrlError(RuntimeError):
    def __init__(self) -> None:
        super().__init__(
            "POSTGRES_DATABASE_URL is not set. Put it in .env (gitignored -- never commit it)."
        )


def connect() -> psycopg2.extensions.connection:
    url = os.environ.get("POSTGRES_DATABASE_URL")
    if not url:
        raise MissingDatabaseUrlError()
    return psycopg2.connect(url)


def _get_or_create_jurisdiction(cur, jurisdiction: IRJurisdiction) -> str:
    cur.execute(
        "SELECT id FROM jurisdiction WHERE level = %s AND name = %s",
        (jurisdiction.level, jurisdiction.name),
    )
    row = cur.fetchone()
    if row:
        return str(row[0])
    jurisdiction_id = str(uuid.uuid4())
    cur.execute(
        "INSERT INTO jurisdiction (id, level, name, abbreviation) VALUES (%s, %s, %s, %s)",
        (jurisdiction_id, jurisdiction.level, jurisdiction.name, jurisdiction.abbreviation),
    )
    return jurisdiction_id


def _resolve_code_node_id(
    cur,
    jurisdiction_id: str,
    citation: str,
    citation_to_id: dict[str, str],
) -> str | None:
    """Looks up a code_node's id by (jurisdiction_id, citation) -- first in
    this run's in-memory cache, then in the database (for a node an earlier
    run already wrote)."""
    if citation in citation_to_id:
        return citation_to_id[citation]
    cur.execute(
        "SELECT id FROM code_node WHERE jurisdiction_id = %s AND citation = %s",
        (jurisdiction_id, citation),
    )
    row = cur.fetchone()
    if row:
        citation_to_id[citation] = str(row[0])
        return str(row[0])
    return None


def _get_or_create_code_node(
    cur,
    jurisdiction_id: str,
    node: IRCodeNode,
    identifier_to_id: dict[str, str],
    citation_to_id: dict[str, str],
) -> tuple[str, bool]:
    """Returns (node_id, created). Dedups by (jurisdiction_id, citation) --
    see module docstring for why, not by `node.identifier` (which has no
    column to persist to in the real schema). `identifier_to_id` maps this
    run's IR identifiers to real database ids, so later nodes/statute
    versions in the same document can resolve their parent/code_node by the
    IR identifier they were given, even though the database itself doesn't
    store that identifier."""
    existing_id = _resolve_code_node_id(cur, jurisdiction_id, node.citation, citation_to_id)
    if existing_id is not None:
        identifier_to_id[node.identifier] = existing_id
        return existing_id, False

    node_id = str(uuid.uuid4())
    parent_id = identifier_to_id.get(node.parent_identifier) if node.parent_identifier else None
    cur.execute(
        """INSERT INTO code_node
           (id, jurisdiction_id, node_type, parent_id, citation, heading, sort_order, source_url)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        (
            node_id,
            jurisdiction_id,
            node.node_type,
            parent_id,
            node.citation,
            node.heading,
            node.sort_order,
            node.source_url,
        ),
    )
    identifier_to_id[node.identifier] = node_id
    citation_to_id[node.citation] = node_id
    return node_id, True


def _write_statute_version(cur, code_node_id: str, version: IRStatuteVersion) -> bool:
    """Same change-detection rule as `schema_writer.py`: a changed
    source_hash closes out the current (end_date IS NULL) row and inserts a
    new one; an unchanged hash writes nothing. Returns True if a new row
    was written."""
    cur.execute(
        "SELECT id, source_hash FROM statute_version WHERE code_node_id = %s AND end_date IS NULL",
        (code_node_id,),
    )
    current = cur.fetchone()

    if current and current[1] == version.source_hash:
        return False

    if current:
        cur.execute(
            "UPDATE statute_version SET end_date = %s WHERE id = %s",
            (version.effective_date, current[0]),
        )

    cur.execute(
        """INSERT INTO statute_version
           (id, code_node_id, effective_date, end_date, status, raw_text, raw_format, source_hash)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        (
            str(uuid.uuid4()),
            code_node_id,
            version.effective_date,
            version.end_date,
            version.status,
            version.raw_text,
            version.raw_format,
            version.source_hash,
        ),
    )
    return True


def write_document(conn, document: IRDocument) -> dict[str, int]:
    """Writes one IRDocument's nodes and statute versions inside a single
    transaction -- commits only if everything succeeds, rolls back on any
    exception. Returns the same stats shape as `schema_writer.write_document`."""
    cur = conn.cursor()
    try:
        jurisdiction_id = _get_or_create_jurisdiction(cur, document.jurisdiction)

        identifier_to_id: dict[str, str] = {}
        citation_to_id: dict[str, str] = {}
        nodes_written = 0
        for node in document.nodes:
            _, created = _get_or_create_code_node(cur, jurisdiction_id, node, identifier_to_id, citation_to_id)
            if created:
                nodes_written += 1

        versions_inserted = 0
        versions_unchanged = 0
        for version in document.statute_versions:
            code_node_id = identifier_to_id.get(version.code_node_identifier)
            if code_node_id is None:
                raise ValueError(
                    f"statute_version references unknown code_node_identifier: {version.code_node_identifier!r}"
                )
            if _write_statute_version(cur, code_node_id, version):
                versions_inserted += 1
            else:
                versions_unchanged += 1

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()

    return {
        "nodes_written": nodes_written,
        "nodes_total": len(document.nodes),
        "versions_inserted": versions_inserted,
        "versions_unchanged": versions_unchanged,
    }
