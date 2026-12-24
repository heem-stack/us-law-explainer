"""Writes normalized `IRDocument`s into the real Postgres schema
(docs/mvp-tech-spec.md §4: jurisdiction / code_node / statute_version),
mirroring `apps/ingestion/federal`'s `common/schema_writer.py` structure
(get-or-create jurisdiction, get-or-create code_node, source_hash-gated
statute_version insert) but targeting the real, live database via
`psycopg`, with two corrections verified against the actual deployed
schema rather than assumed:

1. `code_node` has **no** `source_identifier` column and no unique
   constraint keyed on one (federal's sqlite writer assumes one -- that
   assumption doesn't hold against the real schema). This module dedupes
   `code_node` rows on `(jurisdiction_id, citation)` instead. `write_document`
   verifies citation uniqueness *within the document being written* before
   writing anything, and raises `LoadError` if it doesn't hold, rather than
   silently merging two different sections that happened to produce the
   same citation string.
2. `jurisdiction` is found-or-created on `(level, name)`, reusing whatever
   already exists live (e.g. federal's "United States", or another state's
   own ingestion) rather than assuming this is the only writer.

**Transaction discipline, deliberately strict given this writes to a live,
publicly-served database:** nothing in this module calls `conn.commit()`.
The caller owns the transaction boundary -- commit only when you mean it,
and a caller that wants to validate wiring/logic against the real database
without changing anything can open a connection, call `write_document`,
inspect the result, and call `conn.rollback()` instead of `conn.commit()`,
leaving zero trace. See `scripts/ingest_state.py` for the explicit,
opt-in-to-commit entrypoint.
"""

from __future__ import annotations

from typing import Any

import psycopg

from state_ingestion.common.ir import IRCodeNode, IRDocument, IRJurisdiction, IRStatuteVersion
from state_ingestion.config import settings


class LoadError(RuntimeError):
    pass


def connect() -> psycopg.Connection:
    if not settings.postgres_database_url:
        raise LoadError(
            "No database configured. Set POSTGRES_DATABASE_URL in the repo's .env."
        )
    conn = psycopg.connect(settings.postgres_database_url)
    conn.autocommit = False
    return conn


def _get_or_create_jurisdiction(conn: psycopg.Connection, jurisdiction: IRJurisdiction) -> str:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM jurisdiction WHERE level = %s AND name = %s",
            (jurisdiction.level, jurisdiction.name),
        )
        row = cur.fetchone()
        if row:
            return str(row[0])

        cur.execute(
            """INSERT INTO jurisdiction (level, name, abbreviation)
               VALUES (%s, %s, %s) RETURNING id""",
            (jurisdiction.level, jurisdiction.name, jurisdiction.abbreviation),
        )
        return str(cur.fetchone()[0])


def _check_citations_unique(document: IRDocument) -> None:
    """`(jurisdiction_id, citation)` is the dedup key for code_node since
    the real schema has no source_identifier column -- if this document's
    own IR nodes don't have unique citations, that key would silently merge
    two different sections into one code_node row. Verify it holds before
    writing anything, rather than asserting it does."""
    seen: dict[str, str] = {}
    for node in document.nodes:
        if node.citation in seen and seen[node.citation] != node.identifier:
            raise LoadError(
                f"duplicate citation {node.citation!r} on two different IR nodes "
                f"({seen[node.citation]!r} and {node.identifier!r}) -- "
                "(jurisdiction_id, citation) cannot be used as the code_node dedup "
                "key for this document without merging them. Fix the adapter's "
                "citation construction before loading."
            )
        seen[node.citation] = node.identifier


def _get_or_create_code_node(
    conn: psycopg.Connection,
    jurisdiction_id: str,
    node: IRCodeNode,
    identifier_to_id: dict[str, str],
) -> tuple[str, bool]:
    """Returns (code_node_id, created) -- `created` is False when an
    existing row was reused via the (jurisdiction_id, citation) dedup key."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM code_node WHERE jurisdiction_id = %s AND citation = %s",
            (jurisdiction_id, node.citation),
        )
        row = cur.fetchone()
        if row:
            node_id = str(row[0])
            identifier_to_id[node.identifier] = node_id
            return node_id, False

        parent_id = identifier_to_id.get(node.parent_identifier) if node.parent_identifier else None
        cur.execute(
            """INSERT INTO code_node
               (jurisdiction_id, node_type, parent_id, citation, heading, sort_order, source_url)
               VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
            (
                jurisdiction_id,
                node.node_type,
                parent_id,
                node.citation,
                node.heading,
                node.sort_order,
                node.source_url,
            ),
        )
        node_id = str(cur.fetchone()[0])
        identifier_to_id[node.identifier] = node_id
        return node_id, True


def _write_statute_version(conn: psycopg.Connection, code_node_id: str, version: IRStatuteVersion) -> bool:
    """Inserts a new statute_version row if `source_hash` differs from the
    current (end_date IS NULL) row for this code_node, per spec §7's
    change-detection rule; closes out the old row's end_date in that case.
    Returns True if a new row was written, False if unchanged.

    Does not populate `embedding` -- that's a separate, not-yet-built
    pipeline step per spec §5 ("generated via an embedding model at
    ingestion time"), out of scope for this load step; rows load with
    embedding NULL."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, source_hash FROM statute_version WHERE code_node_id = %s AND end_date IS NULL",
            (code_node_id,),
        )
        current = cur.fetchone()

        if current and current[1] == version.source_hash:
            return False  # unchanged since last ingestion

        if current:
            cur.execute(
                "UPDATE statute_version SET end_date = %s WHERE id = %s",
                (version.effective_date, current[0]),
            )

        cur.execute(
            """INSERT INTO statute_version
               (code_node_id, effective_date, end_date, status, raw_text, raw_format, source_hash)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (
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


def write_document(conn: psycopg.Connection, document: IRDocument) -> dict[str, Any]:
    """Writes one IRDocument's nodes and statute versions within the
    caller's existing transaction. Does NOT commit -- see module docstring.
    Returns counts for logging/verification before the caller decides
    whether to commit or roll back."""
    _check_citations_unique(document)

    jurisdiction_id = _get_or_create_jurisdiction(conn, document.jurisdiction)

    identifier_to_id: dict[str, str] = {}
    nodes_created = 0
    nodes_reused = 0
    for node in document.nodes:
        _, created = _get_or_create_code_node(conn, jurisdiction_id, node, identifier_to_id)
        if created:
            nodes_created += 1
        else:
            nodes_reused += 1

    versions_inserted = 0
    versions_unchanged = 0
    for version in document.statute_versions:
        code_node_id = identifier_to_id.get(version.code_node_identifier)
        if code_node_id is None:
            raise LoadError(
                f"statute_version references unknown code_node_identifier: "
                f"{version.code_node_identifier!r} (not present in document.nodes)"
            )
        if _write_statute_version(conn, code_node_id, version):
            versions_inserted += 1
        else:
            versions_unchanged += 1

    return {
        "jurisdiction_id": jurisdiction_id,
        "nodes_created": nodes_created,
        "nodes_reused": nodes_reused,
        "nodes_total": len(document.nodes),
        "versions_inserted": versions_inserted,
        "versions_unchanged": versions_unchanged,
    }
