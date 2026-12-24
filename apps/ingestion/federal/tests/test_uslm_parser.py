"""Tests against a real USLM XML sample: Title 1, Chapter 1 ("Rules of
Construction"), extracted verbatim from OLRC's current release point
(see tests/fixtures/usc_title1_chapter1.xml for provenance)."""

from pathlib import Path

import pytest

from federal_ingestion.sources.uslm.parser import parse_uslm

FIXTURE = Path(__file__).parent / "fixtures" / "usc_title1_chapter1.xml"


def _parse():
    return parse_uslm(FIXTURE.read_bytes())


def test_parses_title_chapter_and_all_eight_sections():
    doc = _parse()
    node_types = [n.node_type for n in doc.nodes]
    assert node_types.count("title") == 1
    assert node_types.count("chapter") == 1
    assert node_types.count("section") == 8


def test_title_node_shape():
    doc = _parse()
    title = next(n for n in doc.nodes if n.node_type == "title")
    assert title.citation == "1 U.S.C."
    assert title.heading == "GENERAL PROVISIONS"
    assert title.parent_identifier is None
    assert title.identifier == "/us/usc/t1"


def test_chapter_is_child_of_title():
    doc = _parse()
    title = next(n for n in doc.nodes if n.node_type == "title")
    chapter = next(n for n in doc.nodes if n.node_type == "chapter")
    assert chapter.parent_identifier == title.identifier
    assert chapter.citation == "1 U.S.C. ch. 1"
    assert chapter.heading == "RULES OF CONSTRUCTION"


def test_section_1_citation_heading_and_parent():
    doc = _parse()
    chapter = next(n for n in doc.nodes if n.node_type == "chapter")
    section_1 = next(n for n in doc.nodes if n.identifier == "/us/usc/t1/s1")
    assert section_1.citation == "1 U.S.C. § 1"
    assert section_1.heading == "Words denoting number, gender, and so forth"
    assert section_1.parent_identifier == chapter.identifier


def test_section_1_statute_version_has_real_legal_text():
    doc = _parse()
    version = next(v for v in doc.statute_versions if v.code_node_identifier == "/us/usc/t1/s1")
    assert version.raw_format == "uslm_xml"
    assert version.status == "active"
    assert "In determining the meaning of any Act of Congress" in version.raw_text
    assert "words importing the singular include and apply to several persons" in version.raw_text


def test_every_leaf_text_node_gets_exactly_one_statute_version():
    # Sections 1-6 carry their <content> directly; sections 7-8 push it down
    # into three <subsection> children each instead (real structure in this
    # fixture) — both shapes must end up with exactly one statute_version
    # per text-bearing node.
    doc = _parse()
    version_identifiers = [v.code_node_identifier for v in doc.statute_versions]
    assert len(version_identifiers) == len(set(version_identifiers))
    assert set(version_identifiers) == {
        "/us/usc/t1/s1", "/us/usc/t1/s2", "/us/usc/t1/s3", "/us/usc/t1/s4",
        "/us/usc/t1/s5", "/us/usc/t1/s6",
        "/us/usc/t1/s7/a", "/us/usc/t1/s7/b", "/us/usc/t1/s7/c",
        "/us/usc/t1/s8/a", "/us/usc/t1/s8/b", "/us/usc/t1/s8/c",
    }


def test_section_without_direct_content_has_subsection_child_with_text():
    doc = _parse()
    section_7 = next(n for n in doc.nodes if n.identifier == "/us/usc/t1/s7")
    subsection_7a = next(n for n in doc.nodes if n.identifier == "/us/usc/t1/s7/a")
    assert subsection_7a.parent_identifier == section_7.identifier
    assert subsection_7a.citation == "1 U.S.C. § 7(a)"
    version = next(v for v in doc.statute_versions if v.code_node_identifier == "/us/usc/t1/s7/a")
    assert "an individual shall be considered married" in version.raw_text


def test_source_hash_is_stable_and_changes_with_text():
    doc = _parse()
    version = next(v for v in doc.statute_versions if v.code_node_identifier == "/us/usc/t1/s1")
    doc_again = _parse()
    version_again = next(v for v in doc_again.statute_versions if v.code_node_identifier == "/us/usc/t1/s1")
    assert version.source_hash == version_again.source_hash

    other_version = next(v for v in doc.statute_versions if v.code_node_identifier == "/us/usc/t1/s2")
    assert other_version.source_hash != version.source_hash


def test_non_structural_notes_are_not_emitted_as_code_nodes():
    doc = _parse()
    # The fixture's chapter has amendment-history <notes>/<note> elements
    # (editorial, not legal text) that must not appear as citable nodes.
    assert all(n.node_type != "note" for n in doc.nodes)
    assert all(n.node_type != "notes" for n in doc.nodes)


def test_raises_on_document_without_main_instead_of_silently_returning_empty():
    no_main = b'<uscDoc xmlns="http://xml.house.gov/schemas/uslm/1.0"><meta/></uscDoc>'
    with pytest.raises(ValueError, match="main"):
        parse_uslm(no_main)
