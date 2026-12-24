from datetime import date

import httpx
import pytest
import respx

from state_ingestion.sources.dc.adapter import DcAdapter
from state_ingestion.sources.dc.client import DcCodeClient, DcCodeError, _child_text
from lxml import etree

# Mirrors the real structure fetched during the format audit from
# raw.githubusercontent.com/dccouncil/law-xml/main/us/dc/council/code/titles/1/
# (index.xml's nested <container>/<xi:include> tree, and one real section
# file, 1-101.xml), trimmed to a small tree for testing.
INDEX_XML = """<?xml version='1.0' encoding='utf-8'?>
<container xmlns="https://code.dccouncil.us/schemas/dc-library"
           xmlns:xi="http://www.w3.org/2001/XInclude" containing-doc="D.C. Code">
  <prefix>Title</prefix>
  <num>1</num>
  <heading>Government Organization.</heading>
  <container>
    <prefix>Chapter</prefix>
    <num>1</num>
    <heading>District of Columbia Government Development.</heading>
    <container>
      <prefix>Subchapter</prefix>
      <num>I</num>
      <heading>District of Columbia Establishment.</heading>
      <xi:include href="./sections/1-101.xml"/>
      <xi:include href="./sections/1-102.xml"/>
    </container>
  </container>
</container>
"""

SECTION_1_101_XML = """<?xml version='1.0' encoding='utf-8'?>
<section xmlns="https://code.dccouncil.us/schemas/dc-library">
  <num>1-101</num>
  <heading>Territorial area.</heading>
  <text>The District of Columbia is that portion of the territory of the United States ceded by the State of Maryland for the permanent seat of government of the United States.</text>
</section>
"""

SECTION_1_102_XML = """<?xml version='1.0' encoding='utf-8'?>
<section xmlns="https://code.dccouncil.us/schemas/dc-library">
  <num>1-102</num>
  <heading>Another section.</heading>
  <text>Placeholder body text for the second section.</text>
</section>
"""


@respx.mock
def test_dc_adapter_resolves_xincludes_into_ir_document():
    base = "https://raw.githubusercontent.com/dccouncil/law-xml/main/us/dc/council/code/titles/1/"
    respx.get(base + "index.xml").mock(return_value=httpx.Response(200, content=INDEX_XML.encode()))
    respx.get(base + "sections/1-101.xml").mock(
        return_value=httpx.Response(200, content=SECTION_1_101_XML.encode())
    )
    respx.get(base + "sections/1-102.xml").mock(
        return_value=httpx.Response(200, content=SECTION_1_102_XML.encode())
    )

    adapter = DcAdapter(title_numbers=["1"])
    doc = adapter.fetch()

    assert doc.jurisdiction.abbreviation == "DC"
    # title container + chapter container + subchapter container + 2 sections = 5
    assert len(doc.nodes) == 5
    assert len(doc.statute_versions) == 2

    section_101 = next(n for n in doc.nodes if n.citation == "D.C. Code § 1-101")
    subchapter = next(n for n in doc.nodes if n.heading == "District of Columbia Establishment.")
    assert section_101.parent_identifier == subchapter.identifier

    assert any("ceded by the State of Maryland" in v.raw_text for v in doc.statute_versions)
    assert all(v.raw_format == "state_xml" for v in doc.statute_versions)


@respx.mock
def test_dc_adapter_respects_max_sections_limit():
    base = "https://raw.githubusercontent.com/dccouncil/law-xml/main/us/dc/council/code/titles/1/"
    respx.get(base + "index.xml").mock(return_value=httpx.Response(200, content=INDEX_XML.encode()))
    respx.get(base + "sections/1-101.xml").mock(
        return_value=httpx.Response(200, content=SECTION_1_101_XML.encode())
    )
    # Deliberately no mock for 1-102.xml: if the limit didn't work, this
    # test would fail with a connection error instead of silently passing.

    adapter = DcAdapter(title_numbers=["1"], max_sections_per_title=1)
    doc = adapter.fetch()

    assert len(doc.statute_versions) == 1


def test_dc_adapter_rejects_as_of():
    adapter = DcAdapter()
    with pytest.raises(NotImplementedError):
        adapter.fetch(as_of=date(2020, 1, 1))


def test_child_text_captures_nested_inline_markup():
    """`<text>` can carry an inline element (e.g. a cross-reference `<cite>`)
    -- `.text` alone would silently drop everything after it; `_child_text`
    must capture the full text via itertext()."""
    section_xml = """<?xml version='1.0' encoding='utf-8'?>
    <section xmlns="https://code.dccouncil.us/schemas/dc-library">
      <num>1-101</num>
      <text>See <cite path="x">section 1-102</cite> for more.</text>
    </section>
    """
    el = etree.fromstring(section_xml.encode())
    assert _child_text(el, "text") == "See section 1-102 for more."


def test_child_text_skips_xml_comments():
    """A container/section file with an XML comment among its children must
    not crash `etree.QName()` (comments have a non-string `.tag`)."""
    section_xml = """<?xml version='1.0' encoding='utf-8'?>
    <section xmlns="https://code.dccouncil.us/schemas/dc-library">
      <num>1-101</num>
      <!-- an editorial comment in the source XML -->
      <text>Body text.</text>
    </section>
    """
    el = etree.fromstring(section_xml.encode())
    assert _child_text(el, "text") == "Body text."


@respx.mock
def test_walk_title_skips_comment_nodes_in_container_tree():
    index_with_comment = """<?xml version='1.0' encoding='utf-8'?>
    <container xmlns="https://code.dccouncil.us/schemas/dc-library"
               xmlns:xi="http://www.w3.org/2001/XInclude">
      <prefix>Title</prefix>
      <num>1</num>
      <!-- a comment sitting directly among the container's children -->
      <xi:include href="./sections/1-101.xml"/>
    </container>
    """
    base = "https://raw.githubusercontent.com/dccouncil/law-xml/main/us/dc/council/code/titles/1/"
    respx.get(base + "index.xml").mock(
        return_value=httpx.Response(200, content=index_with_comment.encode())
    )
    respx.get(base + "sections/1-101.xml").mock(
        return_value=httpx.Response(200, content=SECTION_1_101_XML.encode())
    )

    with DcCodeClient() as client:
        from state_ingestion.sources.dc.client import walk_title

        tree = walk_title(client, "1")
    assert len(tree["sections"]) == 1


@respx.mock
def test_get_title_index_raises_on_unexpected_root_element():
    base = "https://raw.githubusercontent.com/dccouncil/law-xml/main/us/dc/council/code/titles/1/"
    respx.get(base + "index.xml").mock(
        return_value=httpx.Response(200, content=b"<not-a-container/>")
    )
    with DcCodeClient() as client, pytest.raises(DcCodeError):
        client.get_title_index("1")


# Regression: a real load.py rollback-test against the live production
# database caught two different "Part A" containers (under different
# subchapters) producing the identical citation "D.C. Code Part A" when
# citations were built from just a container's own prefix+num -- that would
# have silently merged two unrelated containers under the
# (jurisdiction_id, citation) dedup key used to load code_node rows.
INDEX_XML_WITH_SIBLING_PART_COLLISION = """<?xml version='1.0' encoding='utf-8'?>
<container xmlns="https://code.dccouncil.us/schemas/dc-library"
           xmlns:xi="http://www.w3.org/2001/XInclude">
  <prefix>Title</prefix>
  <num>1</num>
  <container>
    <prefix>Subchapter</prefix>
    <num>II</num>
    <container>
      <prefix>Part</prefix>
      <num>A</num>
      <xi:include href="./sections/1-101.xml"/>
    </container>
  </container>
  <container>
    <prefix>Subchapter</prefix>
    <num>III</num>
    <container>
      <prefix>Part</prefix>
      <num>A</num>
      <xi:include href="./sections/1-102.xml"/>
    </container>
  </container>
</container>
"""


@respx.mock
def test_dc_adapter_gives_sibling_containers_with_same_prefix_num_distinct_citations():
    base = "https://raw.githubusercontent.com/dccouncil/law-xml/main/us/dc/council/code/titles/1/"
    respx.get(base + "index.xml").mock(
        return_value=httpx.Response(200, content=INDEX_XML_WITH_SIBLING_PART_COLLISION.encode())
    )
    respx.get(base + "sections/1-101.xml").mock(
        return_value=httpx.Response(200, content=SECTION_1_101_XML.encode())
    )
    respx.get(base + "sections/1-102.xml").mock(
        return_value=httpx.Response(200, content=SECTION_1_102_XML.encode())
    )

    adapter = DcAdapter(title_numbers=["1"])
    doc = adapter.fetch()

    citations = [n.citation for n in doc.nodes if n.citation.endswith("Part A")]
    assert len(citations) == 2
    assert len(set(citations)) == 2, f"citations collided: {citations}"
    assert "Subchapter II" in citations[0] or "Subchapter III" in citations[0]
