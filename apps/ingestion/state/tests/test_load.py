"""Unit tests for load.py's pure logic, using a fake in-memory connection
rather than the real Postgres database -- so the test suite runs without
live credentials or network access. The real database was validated
manually, inside rolled-back transactions that left no trace; see
QA_REPORT.md / the ingestion write-up for that verification record.
"""

from datetime import date

import pytest

from state_ingestion.common.ir import IRCodeNode, IRDocument, IRJurisdiction, IRStatuteVersion
from state_ingestion.load import LoadError, _check_citations_unique, write_document


class _FakeCursor:
    def __init__(self, db: "_FakeDb") -> None:
        self.db = db
        self._last_result = None

    def __enter__(self) -> "_FakeCursor":
        return self

    def __exit__(self, *exc: object) -> None:
        pass

    def execute(self, sql: str, params: tuple = ()) -> None:
        sql_lower = sql.strip().lower()
        if sql_lower.startswith("select id from jurisdiction"):
            level, name = params
            match = next(
                (j for j in self.db.jurisdictions.values() if j["level"] == level and j["name"] == name),
                None,
            )
            self._last_result = (match["id"],) if match else None
        elif sql_lower.startswith("insert into jurisdiction"):
            level, name, abbreviation = params
            jid = f"jur-{len(self.db.jurisdictions) + 1}"
            self.db.jurisdictions[jid] = {"id": jid, "level": level, "name": name, "abbreviation": abbreviation}
            self._last_result = (jid,)
        elif sql_lower.startswith("select id from code_node"):
            jurisdiction_id, citation = params
            match = next(
                (
                    n
                    for n in self.db.code_nodes.values()
                    if n["jurisdiction_id"] == jurisdiction_id and n["citation"] == citation
                ),
                None,
            )
            self._last_result = (match["id"],) if match else None
        elif sql_lower.startswith("insert into code_node"):
            jurisdiction_id, node_type, parent_id, citation, heading, sort_order, source_url = params
            nid = f"node-{len(self.db.code_nodes) + 1}"
            self.db.code_nodes[nid] = {
                "id": nid,
                "jurisdiction_id": jurisdiction_id,
                "node_type": node_type,
                "parent_id": parent_id,
                "citation": citation,
            }
            self._last_result = (nid,)
        elif sql_lower.startswith("select id, source_hash from statute_version"):
            (code_node_id,) = params
            match = next(
                (
                    v
                    for v in self.db.statute_versions.values()
                    if v["code_node_id"] == code_node_id and v["end_date"] is None
                ),
                None,
            )
            self._last_result = (match["id"], match["source_hash"]) if match else None
        elif sql_lower.startswith("update statute_version set end_date"):
            end_date, version_id = params
            self.db.statute_versions[version_id]["end_date"] = end_date
            self._last_result = None
        elif sql_lower.startswith("insert into statute_version"):
            code_node_id, effective_date, end_date, status, raw_text, raw_format, source_hash = params
            vid = f"ver-{len(self.db.statute_versions) + 1}"
            self.db.statute_versions[vid] = {
                "id": vid,
                "code_node_id": code_node_id,
                "effective_date": effective_date,
                "end_date": end_date,
                "status": status,
                "raw_text": raw_text,
                "source_hash": source_hash,
            }
            self._last_result = None
        else:
            raise AssertionError(f"unhandled SQL in fake cursor: {sql!r}")

    def fetchone(self):
        return self._last_result


class _FakeDb:
    def __init__(self) -> None:
        self.jurisdictions: dict[str, dict] = {}
        self.code_nodes: dict[str, dict] = {}
        self.statute_versions: dict[str, dict] = {}


class _FakeConnection:
    def __init__(self) -> None:
        self.db = _FakeDb()

    def cursor(self) -> _FakeCursor:
        return _FakeCursor(self.db)


def _simple_document() -> IRDocument:
    return IRDocument(
        jurisdiction=IRJurisdiction(name="New York", abbreviation="NY"),
        nodes=[
            IRCodeNode(
                identifier="/ny/pen",
                parent_identifier=None,
                node_type="chapter",
                citation="NY Penal Law",
                heading=None,
                sort_order=0,
                source_url=None,
            ),
            IRCodeNode(
                identifier="/ny/pen/1.00",
                parent_identifier="/ny/pen",
                node_type="section",
                citation="NY Penal Law § 1.00",
                heading="Short title",
                sort_order=1,
                source_url=None,
            ),
        ],
        statute_versions=[
            IRStatuteVersion(
                code_node_identifier="/ny/pen/1.00",
                effective_date=date(2026, 1, 1),
                status="active",
                raw_text="Short title text.",
                raw_format="state_xml",
                source_hash="abc123",
            )
        ],
    )


def test_check_citations_unique_passes_for_distinct_citations():
    _check_citations_unique(_simple_document())  # no exception


def test_check_citations_unique_raises_on_duplicate():
    doc = _simple_document()
    doc.nodes.append(
        IRCodeNode(
            identifier="/ny/pen/other",
            parent_identifier="/ny/pen",
            node_type="section",
            citation="NY Penal Law § 1.00",  # duplicate of an existing node's citation
            heading=None,
            sort_order=2,
            source_url=None,
        )
    )
    with pytest.raises(LoadError, match="duplicate citation"):
        _check_citations_unique(doc)


def test_write_document_creates_jurisdiction_nodes_and_version():
    conn = _FakeConnection()
    result = write_document(conn, _simple_document())

    assert result["nodes_created"] == 2
    assert result["nodes_reused"] == 0
    assert result["versions_inserted"] == 1
    assert result["versions_unchanged"] == 0
    assert len(conn.db.jurisdictions) == 1
    assert len(conn.db.code_nodes) == 2
    assert len(conn.db.statute_versions) == 1

    section_node = next(n for n in conn.db.code_nodes.values() if n["citation"] == "NY Penal Law § 1.00")
    chapter_node = next(n for n in conn.db.code_nodes.values() if n["citation"] == "NY Penal Law")
    assert section_node["parent_id"] == chapter_node["id"]


def test_write_document_is_idempotent_within_same_connection():
    """Writing the identical document twice must reuse the jurisdiction and
    code_node rows and detect the statute_version as unchanged, rather than
    duplicating anything -- the real behavior that matters for re-running
    ingestion without creating duplicate history."""
    conn = _FakeConnection()
    write_document(conn, _simple_document())
    result2 = write_document(conn, _simple_document())

    assert result2["nodes_created"] == 0
    assert result2["nodes_reused"] == 2
    assert result2["versions_inserted"] == 0
    assert result2["versions_unchanged"] == 1
    assert len(conn.db.code_nodes) == 2  # not duplicated
    assert len(conn.db.statute_versions) == 1  # not duplicated


def test_write_document_inserts_new_version_and_closes_old_one_when_text_changes():
    conn = _FakeConnection()
    write_document(conn, _simple_document())

    changed_doc = _simple_document()
    changed_doc.statute_versions[0].raw_text = "Amended short title text."
    changed_doc.statute_versions[0].source_hash = "def456"
    changed_doc.statute_versions[0].effective_date = date(2026, 6, 1)

    result = write_document(conn, changed_doc)

    assert result["versions_inserted"] == 1
    assert result["versions_unchanged"] == 0
    assert len(conn.db.statute_versions) == 2

    old_version = next(v for v in conn.db.statute_versions.values() if v["source_hash"] == "abc123")
    new_version = next(v for v in conn.db.statute_versions.values() if v["source_hash"] == "def456")
    assert old_version["end_date"] == date(2026, 6, 1)
    assert new_version["end_date"] is None


def test_write_document_reuses_existing_jurisdiction_across_two_documents():
    """A second, unrelated document for the same jurisdiction (e.g. a
    second law chapter) must reuse the existing jurisdiction row rather
    than creating a duplicate -- mirrors reusing an already-seeded
    jurisdiction like the live database's existing federal/CA/TX rows."""
    conn = _FakeConnection()
    write_document(conn, _simple_document())

    second_doc = IRDocument(
        jurisdiction=IRJurisdiction(name="New York", abbreviation="NY"),
        nodes=[
            IRCodeNode(
                identifier="/ny/edn",
                parent_identifier=None,
                node_type="chapter",
                citation="NY Education Law",
                heading=None,
                sort_order=0,
                source_url=None,
            )
        ],
    )
    write_document(conn, second_doc)

    assert len(conn.db.jurisdictions) == 1


def test_write_document_raises_for_statute_version_with_unknown_code_node_identifier():
    doc = IRDocument(
        jurisdiction=IRJurisdiction(name="New York", abbreviation="NY"),
        nodes=[],
        statute_versions=[
            IRStatuteVersion(
                code_node_identifier="/does/not/exist",
                effective_date=date(2026, 1, 1),
                status="active",
                raw_text="orphan",
                raw_format="state_xml",
                source_hash="x",
            )
        ],
    )
    with pytest.raises(LoadError, match="unknown code_node_identifier"):
        write_document(conn=_FakeConnection(), document=doc)
