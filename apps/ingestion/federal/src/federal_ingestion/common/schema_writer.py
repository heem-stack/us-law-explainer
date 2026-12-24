"""Writes normalized IR into a store shaped exactly like the documented
Postgres schema (docs/mvp-tech-spec.md §4: jurisdiction, code_node,
statute_version) — but backed by SQLite, so the ETL logic can be built and
tested independently of a live Postgres connection, per this workstream's
brief. Column names and the versioning rule (§7: a changed `source_hash`
creates a new `statute_version` row rather than mutating the old one) match
the Postgres DDL; swapping this out for a real `psycopg`/SQLAlchemy writer
once the database is available should not require touching any parser.
"""

from __future__ import annotations

import sqlite3
import uuid
from pathlib import Path

from federal_ingestion.common.ir import IRCodeNode, IRDocument, IRJurisdiction, IRStatuteVersion

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS jurisdiction (
    id              TEXT PRIMARY KEY,
    level           TEXT NOT NULL CHECK (level IN ('federal', 'state')),
    name            TEXT NOT NULL,
    parent_id       TEXT REFERENCES jurisdiction(id),
    abbreviation    TEXT,
    created_at      TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS code_node (
    id                  TEXT PRIMARY KEY,
    jurisdiction_id     TEXT NOT NULL REFERENCES jurisdiction(id),
    node_type           TEXT NOT NULL,
    parent_id           TEXT REFERENCES code_node(id),
    citation            TEXT NOT NULL,
    heading             TEXT,
    sort_order          INTEGER,
    source_url          TEXT,
    source_identifier   TEXT NOT NULL,
    UNIQUE (jurisdiction_id, source_identifier)
);

CREATE TABLE IF NOT EXISTS statute_version (
    id              TEXT PRIMARY KEY,
    code_node_id    TEXT NOT NULL REFERENCES code_node(id),
    effective_date  TEXT NOT NULL,
    end_date        TEXT,
    status          TEXT NOT NULL CHECK (status IN ('active', 'amended', 'repealed', 'superseded')),
    raw_text        TEXT NOT NULL,
    raw_format      TEXT NOT NULL,
    source_hash     TEXT NOT NULL,
    ingested_at     TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_statute_version_code_node ON statute_version(code_node_id);
"""


def connect(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA_SQL)
    return conn


def _get_or_create_jurisdiction(conn: sqlite3.Connection, jurisdiction: IRJurisdiction) -> str:
    row = conn.execute(
        "SELECT id FROM jurisdiction WHERE level = ? AND name = ?",
        (jurisdiction.level, jurisdiction.name),
    ).fetchone()
    if row:
        return row[0]
    jurisdiction_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO jurisdiction (id, level, name, abbreviation) VALUES (?, ?, ?, ?)",
        (jurisdiction_id, jurisdiction.level, jurisdiction.name, jurisdiction.abbreviation),
    )
    return jurisdiction_id


def _resolve_code_node_id(
    conn: sqlite3.Connection,
    jurisdiction_id: str,
    identifier: str,
    identifier_to_id: dict[str, str],
) -> str | None:
    """Looks up a code_node's id by its source identifier — first in this
    run's in-memory cache, then (for identifiers from code_node rows an
    earlier run already wrote, e.g. when a re-ingestion sends only changed
    statute_versions without resending every ancestor node) in the DB."""
    if identifier in identifier_to_id:
        return identifier_to_id[identifier]
    row = conn.execute(
        "SELECT id FROM code_node WHERE jurisdiction_id = ? AND source_identifier = ?",
        (jurisdiction_id, identifier),
    ).fetchone()
    if row:
        identifier_to_id[identifier] = row[0]
        return row[0]
    return None


def _get_or_create_code_node(
    conn: sqlite3.Connection,
    jurisdiction_id: str,
    node: IRCodeNode,
    identifier_to_id: dict[str, str],
) -> tuple[str, bool]:
    """Returns (node_id, created) — `created` is False when a code_node with
    this source_identifier already existed (in this run's cache or in the DB)."""
    existing_id = _resolve_code_node_id(conn, jurisdiction_id, node.identifier, identifier_to_id)
    if existing_id is not None:
        return existing_id, False

    node_id = str(uuid.uuid4())
    parent_id = (
        _resolve_code_node_id(conn, jurisdiction_id, node.parent_identifier, identifier_to_id)
        if node.parent_identifier
        else None
    )
    conn.execute(
        """INSERT INTO code_node
           (id, jurisdiction_id, node_type, parent_id, citation, heading, sort_order, source_url, source_identifier)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            node_id,
            jurisdiction_id,
            node.node_type,
            parent_id,
            node.citation,
            node.heading,
            node.sort_order,
            node.source_url,
            node.identifier,
        ),
    )
    identifier_to_id[node.identifier] = node_id
    return node_id, True


def _write_statute_version(conn: sqlite3.Connection, code_node_id: str, version: IRStatuteVersion) -> bool:
    """Inserts a new statute_version row if `source_hash` differs from the
    current (end_date IS NULL) row for this code_node; closes out the old
    row's end_date in that case. Returns True if a new row was written."""
    current = conn.execute(
        "SELECT id, source_hash FROM statute_version WHERE code_node_id = ? AND end_date IS NULL",
        (code_node_id,),
    ).fetchone()

    if current and current[1] == version.source_hash:
        return False  # unchanged since last ingestion — no new version

    if current:
        conn.execute(
            "UPDATE statute_version SET end_date = ? WHERE id = ?",
            (version.effective_date.isoformat(), current[0]),
        )

    conn.execute(
        """INSERT INTO statute_version
           (id, code_node_id, effective_date, end_date, status, raw_text, raw_format, source_hash)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            str(uuid.uuid4()),
            code_node_id,
            version.effective_date.isoformat(),
            version.end_date.isoformat() if version.end_date else None,
            version.status,
            version.raw_text,
            version.raw_format,
            version.source_hash,
        ),
    )
    return True


def write_document(conn: sqlite3.Connection, document: IRDocument) -> dict[str, int]:
    """Writes one IRDocument's nodes and statute versions. Returns counts for
    logging: nodes written/reused, and statute_versions newly inserted vs.
    unchanged (same source_hash as the current version)."""
    jurisdiction_id = _get_or_create_jurisdiction(conn, document.jurisdiction)

    identifier_to_id: dict[str, str] = {}
    nodes_written = 0
    for node in document.nodes:
        _, created = _get_or_create_code_node(conn, jurisdiction_id, node, identifier_to_id)
        if created:
            nodes_written += 1

    versions_inserted = 0
    versions_unchanged = 0
    for version in document.statute_versions:
        code_node_id = _resolve_code_node_id(
            conn, jurisdiction_id, version.code_node_identifier, identifier_to_id
        )
        if code_node_id is None:
            raise ValueError(
                f"statute_version references unknown code_node_identifier: {version.code_node_identifier!r}"
            )
        if _write_statute_version(conn, code_node_id, version):
            versions_inserted += 1
        else:
            versions_unchanged += 1

    conn.commit()
    return {
        "nodes_written": nodes_written,
        "nodes_total": len(document.nodes),
        "versions_inserted": versions_inserted,
        "versions_unchanged": versions_unchanged,
    }
