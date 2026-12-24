"""Tests against a real Federal Register document, fetched keylessly from
GovInfo's Bulk Data Repository during this workstream (an FAA airworthiness
directive final rule; see tests/fixtures/fr_rule_sample.xml for
provenance — trimmed from the Jan 2, 2026 daily issue to one <RULE>)."""

from datetime import date
from pathlib import Path

import pytest

from federal_ingestion.sources.govinfo.parser import parse_federal_register_day

FIXTURE = Path(__file__).parent / "fixtures" / "fr_rule_sample.xml"


def _parse():
    return parse_federal_register_day(FIXTURE.read_bytes())


def test_parses_one_federal_register_document():
    doc = _parse()
    assert len(doc.nodes) == 1
    assert doc.nodes[0].node_type == "final_rule"  # not a generic label -- this sample is a <RULE>


def test_citation_includes_volume_and_docket():
    doc = _parse()
    node = doc.nodes[0]
    assert node.citation.startswith("91 FR")
    assert "FAA-2025-2273" in node.citation


def test_amends_citation_captures_the_cfr_part_this_document_amends():
    doc = _parse()
    assert doc.nodes[0].amends_citation == "14 CFR Part 39"


def test_heading_is_the_rule_subject():
    doc = _parse()
    assert doc.nodes[0].heading == "Airworthiness Directives; Airbus Helicopters"


def test_issue_date_parsed_from_fedreg_date_element():
    doc = _parse()
    [version] = doc.statute_versions
    assert version.effective_date == date(2026, 1, 2)


def test_statute_version_body_includes_preamble_and_supplementary_info():
    doc = _parse()
    [version] = doc.statute_versions
    assert version.raw_format == "govinfo_xml"
    assert "Federal Aviation Administration (FAA), DOT." in version.raw_text
    assert "The FAA is adopting a new airworthiness directive" in version.raw_text
    # from SUPLINF, confirming both preamble and supplementary sections are captured
    assert "notice of proposed rulemaking (NPRM)" in version.raw_text


def test_raises_on_non_fedreg_root_instead_of_silently_returning_empty():
    with pytest.raises(ValueError, match="FEDREG"):
        parse_federal_register_day(b"<NOTFEDREG>oops</NOTFEDREG>")
