"""Tests the normalize -> schema_writer path end to end against the same
real USLM + eCFR fixtures the parser tests use, plus the change-detection
rule from docs/mvp-tech-spec.md §7: a changed source_hash must create a new
statute_version row (closing out the old one's end_date) rather than
mutating it, so full history is preserved."""

from datetime import date
from pathlib import Path

import pytest

from federal_ingestion.common.schema_writer import connect, write_document
from federal_ingestion.normalize import normalize
from federal_ingestion.sources.ecfr.parser import parse_ecfr_part
from federal_ingestion.sources.uslm.parser import parse_uslm

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def merged_document():
    uslm_doc = parse_uslm((FIXTURES / "usc_title1_chapter1.xml").read_bytes())
    ecfr_doc = parse_ecfr_part(
        (FIXTURES / "ecfr_title1_part1.xml").read_bytes(), title_number=1, as_of=date(2026, 12, 22)
    )
    return normalize(uslm_doc, ecfr_doc)


def test_normalize_merges_sources_under_one_federal_jurisdiction(merged_document):
    assert merged_document.jurisdiction.level == "federal"
    assert merged_document.jurisdiction.name == "United States"
    assert len(merged_document.nodes) == 18  # 16 from USLM (title+chapter+8 sections+6 subsections) + 2 from eCFR
    assert len(merged_document.statute_versions) == 13  # 12 USLM text-bearing nodes + 1 eCFR section


def test_normalize_rejects_non_federal_document():
    from federal_ingestion.common.ir import IRDocument, IRJurisdiction

    state_doc = IRDocument(jurisdiction=IRJurisdiction(level="state", name="New York"))
    with pytest.raises(ValueError, match="federal"):
        normalize(state_doc)


def test_write_document_populates_all_three_tables(tmp_path, merged_document):
    conn = connect(tmp_path / "test.db")
    stats = write_document(conn, merged_document)

    assert stats["nodes_written"] == 18
    assert stats["versions_inserted"] == 13
    assert stats["versions_unchanged"] == 0

    assert conn.execute("SELECT COUNT(*) FROM jurisdiction").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM code_node").fetchone()[0] == 18
    assert conn.execute("SELECT COUNT(*) FROM statute_version").fetchone()[0] == 13


def test_reingesting_identical_content_creates_no_new_rows(tmp_path, merged_document):
    conn = connect(tmp_path / "test.db")
    write_document(conn, merged_document)

    second_run = normalize(
        parse_uslm((FIXTURES / "usc_title1_chapter1.xml").read_bytes()),
        parse_ecfr_part((FIXTURES / "ecfr_title1_part1.xml").read_bytes(), title_number=1, as_of=date(2026, 12, 22)),
    )
    stats = write_document(conn, second_run)

    assert stats["nodes_written"] == 0  # all code_nodes already existed (same source_identifier)
    assert stats["versions_inserted"] == 0
    assert stats["versions_unchanged"] == 13
    assert conn.execute("SELECT COUNT(*) FROM statute_version").fetchone()[0] == 13


def test_reingesting_ecfr_on_a_different_day_reuses_the_same_code_node(tmp_path, merged_document):
    # Regression test for a real bug: the eCFR parser used to embed the
    # as_of date in the node identifier, so re-ingesting the same part on a
    # different day minted a brand-new code_node instead of reusing the
    # existing one — silently defeating change detection on every daily run.
    conn = connect(tmp_path / "test.db")
    write_document(conn, merged_document)

    next_day = normalize(
        parse_ecfr_part(
            (FIXTURES / "ecfr_title1_part1.xml").read_bytes(), title_number=1, as_of=date(2026, 12, 23)
        )
    )
    stats = write_document(conn, next_day)

    assert stats["nodes_written"] == 0  # reused the existing part/section nodes, not new ones
    assert stats["versions_unchanged"] == 1  # same text -> no new statute_version either
    assert conn.execute(
        "SELECT COUNT(*) FROM code_node WHERE source_identifier LIKE '/us/cfr%'"
    ).fetchone()[0] == 2  # still just the one eCFR part + section, not a second copy for the new day


def test_changed_source_text_creates_new_version_and_closes_old_one(tmp_path, merged_document):
    conn = connect(tmp_path / "test.db")
    write_document(conn, merged_document)

    [original_row] = conn.execute(
        "SELECT id, end_date FROM statute_version "
        "WHERE code_node_id = (SELECT id FROM code_node WHERE citation = '1 U.S.C. § 1')"
    ).fetchall()
    assert original_row[1] is None  # current version has no end_date yet

    from federal_ingestion.common.hashing import source_hash
    from federal_ingestion.common.ir import IRDocument, IRStatuteVersion

    amended = IRDocument(
        jurisdiction=merged_document.jurisdiction,
        nodes=[],
        statute_versions=[
            IRStatuteVersion(
                code_node_identifier="/us/usc/t1/s1",
                effective_date=date(2027, 1, 1),
                status="amended",
                raw_text="Amended text that differs from the original section 1.",
                raw_format="uslm_xml",
                source_hash=source_hash("Amended text that differs from the original section 1."),
            )
        ],
    )
    stats = write_document(conn, amended)
    assert stats["versions_inserted"] == 1

    rows = conn.execute(
        "SELECT status, end_date, raw_text FROM statute_version "
        "WHERE code_node_id = (SELECT id FROM code_node WHERE citation = '1 U.S.C. § 1') "
        "ORDER BY ingested_at"
    ).fetchall()
    assert len(rows) == 2  # old row preserved, not mutated
    assert rows[0][1] == "2027-01-01"  # old row's end_date was set
    assert rows[1][0] == "amended"
    assert rows[1][1] is None
    assert "Amended text" in rows[1][2]
