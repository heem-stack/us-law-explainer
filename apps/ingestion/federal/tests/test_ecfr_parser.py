"""Tests against a real eCFR full-text XML sample: 1 CFR Part 1
("Definitions"), fetched live from the eCFR Versioner API during this
workstream (see tests/fixtures/ecfr_title1_part1.xml for provenance)."""

from datetime import date
from pathlib import Path

import pytest

from federal_ingestion.sources.ecfr.parser import parse_ecfr_part

FIXTURE = Path(__file__).parent / "fixtures" / "ecfr_title1_part1.xml"
AS_OF = date(2026, 12, 22)


def _parse():
    return parse_ecfr_part(FIXTURE.read_bytes(), title_number=1, as_of=AS_OF)


def test_parses_part_and_section():
    doc = _parse()
    node_types = sorted(n.node_type for n in doc.nodes)
    assert node_types == ["part", "section"]


def test_part_node_uses_official_citation_from_hierarchy_metadata():
    doc = _parse()
    part = next(n for n in doc.nodes if n.node_type == "part")
    assert part.citation == "1 CFR Part 1"
    assert part.heading == "PART 1—DEFINITIONS"
    assert part.parent_identifier is None


def test_section_is_child_of_part_with_correct_citation():
    doc = _parse()
    part = next(n for n in doc.nodes if n.node_type == "part")
    section = next(n for n in doc.nodes if n.node_type == "section")
    assert section.parent_identifier == part.identifier
    assert section.citation == "1 CFR 1.1"
    assert section.heading == "§ 1.1 Definitions."


def test_identifier_has_no_substitute_date_placeholder_and_no_date_at_all():
    # identifier must be stable across `as_of` values (see parser module
    # docstring) — the date belongs only in source_url, a point-in-time link.
    doc = _parse()
    for node in doc.nodes:
        assert "_SUBSTITUTE_DATE_" not in node.identifier
        assert "2026-12-22" not in node.identifier


def test_source_url_does_carry_the_as_of_date():
    doc = _parse()
    part = next(n for n in doc.nodes if n.node_type == "part")
    assert part.source_url == "https://www.ecfr.gov/on/2026-12-22/title-1/part-1"


def test_identifier_is_stable_across_different_as_of_dates():
    # The real bug this guards against: re-ingesting the same part on a
    # different day must resolve to the SAME code_node (so schema_writer
    # reuses it and compares hashes within it), not mint a new node per day.
    doc_a = parse_ecfr_part(FIXTURE.read_bytes(), title_number=1, as_of=date(2026, 12, 22))
    doc_b = parse_ecfr_part(FIXTURE.read_bytes(), title_number=1, as_of=date(2026, 12, 23))
    identifiers_a = {n.identifier for n in doc_a.nodes}
    identifiers_b = {n.identifier for n in doc_b.nodes}
    assert identifiers_a == identifiers_b
    # statute_versions must also key off the same (date-free) identifier
    assert {v.code_node_identifier for v in doc_a.statute_versions} == {
        v.code_node_identifier for v in doc_b.statute_versions
    }


def test_section_statute_version_has_real_regulatory_text():
    doc = _parse()
    [version] = doc.statute_versions
    assert version.raw_format == "ecfr_xml"
    assert version.effective_date == AS_OF
    assert "Administrative Committee means" in version.raw_text
    assert "Filing" in version.raw_text


def test_doubly_escaped_hierarchy_metadata_on_outer_div_is_still_parsed():
    # The fixture's outer DIV5 has a *double*-HTML-escaped hierarchy_metadata
    # attribute (&amp;quot; instead of &quot;) while the inner DIV8 is only
    # escaped once — the parser must handle both without raising.
    doc = _parse()
    assert len(doc.nodes) == 2


def test_raises_on_non_divn_root_instead_of_silently_returning_empty():
    from lxml import etree

    not_ecfr_xml = etree.tostring(etree.fromstring(b"<NOTECFR>oops</NOTECFR>"))
    with pytest.raises(ValueError, match="DIVn"):
        parse_ecfr_part(not_ecfr_xml, title_number=1, as_of=AS_OF)


def test_raises_on_div_with_unrecognized_type():
    from lxml import etree

    unrecognized = etree.tostring(etree.fromstring(b'<DIV9 TYPE="APPENDIX">x</DIV9>'))
    with pytest.raises(ValueError, match="DIVn"):
        parse_ecfr_part(unrecognized, title_number=1, as_of=AS_OF)
