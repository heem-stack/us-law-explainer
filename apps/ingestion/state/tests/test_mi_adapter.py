from datetime import date

import httpx
import pytest
import respx

from state_ingestion.sources.mi.adapter import MichiganAdapter
from state_ingestion.sources.mi.client import parse_chapter

# Mirrors the real Chapter 5.xml fetched during the format audit from
# legislature.mi.gov/documents/mcl/Chapter%205.xml (utf-16, as the real
# files are), trimmed to one nested child for a parent/child test.
CHAPTER_5_XML = """<?xml version="1.0" encoding="utf-16" ?>
<MCLChapterInfo>
    <DocumentID>813</DocumentID>
    <Repealed>false</Repealed>
    <EditorsNotes />
    <Commentary />
    <History />
    <Name>5</Name>
    <Title>EMERGENCY APPROPRIATIONS</Title>
    <MultiChapter>false</MultiChapter>
    <FirstSectionNumber />
    <LastSectionNumber />
    <MCLDocumentInfoCollection>
        <MCLStatuteInfo>
            <DocumentID>814</DocumentID>
            <Repealed>true</Repealed>
            <EditorsNotes />
            <Commentary />
            <HistoryText />
            <History />
            <Name>Act 120 of 1937</Name>
            <Heading>APPROPRIATIONS FOR EMERGENCY PURPOSES</Heading>
            <LongTitle>5.1-5.5 Repealed. 1984, Act 431, Eff. Mar. 29, 1985.</LongTitle>
            <ShortTitle />
            <StyleClause />
            <MCLDocumentInfoCollection>
                <MCLStatuteInfo>
                    <DocumentID>815</DocumentID>
                    <Repealed>false</Repealed>
                    <Name>5.6</Name>
                    <Heading>Nested section</Heading>
                    <LongTitle>A nested section for parent-linkage testing.</LongTitle>
                    <MCLDocumentInfoCollection />
                </MCLStatuteInfo>
            </MCLDocumentInfoCollection>
        </MCLStatuteInfo>
    </MCLDocumentInfoCollection>
</MCLChapterInfo>
"""


def test_parse_chapter_reads_utf16_bytes_and_nests_statutes():
    xml_bytes = CHAPTER_5_XML.encode("utf-16")
    chapter = parse_chapter(xml_bytes)

    assert chapter["name"] == "5"
    assert chapter["title"] == "EMERGENCY APPROPRIATIONS"
    assert len(chapter["statutes"]) == 1

    act = chapter["statutes"][0]
    assert act["name"] == "Act 120 of 1937"
    assert act["repealed"] is True
    assert "Repealed" in act["text"]
    assert len(act["children"]) == 1
    assert act["children"][0]["name"] == "5.6"
    assert act["children"][0]["repealed"] is False


@respx.mock
def test_michigan_adapter_fetches_and_flattens_chapter():
    respx.get(url__regex=r".*Chapter%205\.xml").mock(
        return_value=httpx.Response(200, content=CHAPTER_5_XML.encode("utf-16"))
    )

    adapter = MichiganAdapter(chapter_numbers=["5"])
    doc = adapter.fetch()

    assert doc.jurisdiction.abbreviation == "MI"
    # chapter node + act node + nested section node = 3
    assert len(doc.nodes) == 3
    chapter_node = next(n for n in doc.nodes if n.node_type == "chapter")
    act_node = next(n for n in doc.nodes if n.citation == "MCL Act 120 of 1937")
    nested_node = next(n for n in doc.nodes if n.citation == "MCL 5.6")
    assert act_node.parent_identifier == chapter_node.identifier
    assert nested_node.parent_identifier == act_node.identifier

    # Both statute entries have confirmed descriptive text -> 2 versions.
    assert len(doc.statute_versions) == 2
    assert all(v.raw_format == "state_xml" for v in doc.statute_versions)


def test_michigan_adapter_rejects_as_of():
    adapter = MichiganAdapter()
    with pytest.raises(NotImplementedError):
        adapter.fetch(as_of=date(2020, 1, 1))
