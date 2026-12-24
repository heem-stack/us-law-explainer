import json
from datetime import date
from pathlib import Path

import httpx
import pytest
import respx

from state_ingestion.sources.ny.adapter import NewYorkAdapter
from state_ingestion.sources.ny.client import NySenateClient, _normalize_text, fetch_law

FIXTURES = Path(__file__).parent / "fixtures"


def _pen_tree_fixture() -> dict:
    return json.loads((FIXTURES / "ny_pen_tree.json").read_text(encoding="utf-8"))


@respx.mock
def test_fetch_law_parses_tree_into_ir_document():
    respx.get("https://legislation.nysenate.gov/api/3/laws/PEN").mock(
        return_value=httpx.Response(200, json=_pen_tree_fixture())
    )

    client = NySenateClient(api_key="test-key")
    doc = fetch_law(client, "PEN")

    # Chapter, Part, and 2 sections = 4 nodes.
    assert len(doc.nodes) == 4
    assert doc.jurisdiction.abbreviation == "NY"

    section_nodes = [n for n in doc.nodes if n.node_type == "section"]
    assert len(section_nodes) == 2
    # lawName ("Penal Law") already contains the word "Law" -- the citation
    # must not append a second one ("NY Penal Law Law § ...").
    assert section_nodes[0].citation == "NY Penal Law § 1.00"
    assert section_nodes[0].heading == "Short title"

    # Each node's own activeDate ("2026-01-01" in the fixture) becomes its
    # statute_version's effective_date, not today's date or the as_of date.
    assert doc.statute_versions[0].effective_date == date(2026, 1, 1)

    # Only the 2 leaf sections carry text -> only 2 statute_version rows,
    # not one for the textless chapter/part nodes.
    assert len(doc.statute_versions) == 2
    assert doc.statute_versions[0].raw_format == "state_xml"
    assert doc.statute_versions[0].status == "active"
    assert "penal law" in doc.statute_versions[0].raw_text.lower()

    # Parent linkage: section -> part -> chapter -> None.
    part_node = next(n for n in doc.nodes if n.node_type == "chapter")
    chapter_node = next(n for n in doc.nodes if n.node_type == "title")
    assert section_nodes[0].parent_identifier == part_node.identifier
    assert part_node.parent_identifier == chapter_node.identifier
    assert chapter_node.parent_identifier is None


@respx.mock
def test_fetch_law_source_hash_changes_when_text_changes():
    fixture = _pen_tree_fixture()
    respx.get("https://legislation.nysenate.gov/api/3/laws/PEN").mock(
        return_value=httpx.Response(200, json=fixture)
    )
    client = NySenateClient(api_key="test-key")
    doc1 = fetch_law(client, "PEN")

    fixture["result"]["documents"]["documents"]["items"][0]["documents"]["items"][0]["text"] += " AMENDED."
    respx.get("https://legislation.nysenate.gov/api/3/laws/PEN").mock(
        return_value=httpx.Response(200, json=fixture)
    )
    doc2 = fetch_law(client, "PEN")

    assert doc1.statute_versions[0].source_hash != doc2.statute_versions[0].source_hash


@respx.mock
def test_fetch_law_sends_as_of_as_the_date_query_param():
    """`as_of` must reach the API as the `date` query param (point-in-time
    retrieval); the mock only matches if respx sees that exact param, so a
    non-matching request here fails with a connection error."""
    respx.get(
        "https://legislation.nysenate.gov/api/3/laws/PEN",
        params={"date": "2020-01-01"},
    ).mock(return_value=httpx.Response(200, json=_pen_tree_fixture()))

    client = NySenateClient(api_key="test-key")
    fetch_law(client, "PEN", as_of=date(2020, 1, 1))


@respx.mock
def test_fetch_law_falls_back_to_as_of_when_node_has_no_active_date():
    """A node's own `activeDate` wins when present (see
    test_fetch_law_uses_each_nodes_own_active_date); `as_of` is only the
    fallback for a node that doesn't carry one."""
    fixture = _pen_tree_fixture()
    del fixture["result"]["documents"]["documents"]["items"][0]["documents"]["items"][0]["activeDate"]
    respx.get(
        "https://legislation.nysenate.gov/api/3/laws/PEN",
        params={"date": "2020-01-01"},
    ).mock(return_value=httpx.Response(200, json=fixture))

    client = NySenateClient(api_key="test-key")
    doc = fetch_law(client, "PEN", as_of=date(2020, 1, 1))

    assert doc.statute_versions[0].effective_date == date(2020, 1, 1)


@respx.mock
def test_new_york_adapter_merges_multiple_law_chapters():
    respx.get("https://legislation.nysenate.gov/api/3/laws/PEN").mock(
        return_value=httpx.Response(200, json=_pen_tree_fixture())
    )
    edn_fixture = _pen_tree_fixture()
    edn_fixture["result"]["info"]["lawId"] = "EDN"
    edn_fixture["result"]["documents"]["lawId"] = "EDN"
    edn_fixture["result"]["documents"]["lawName"] = "Education Law"
    respx.get("https://legislation.nysenate.gov/api/3/laws/EDN").mock(
        return_value=httpx.Response(200, json=edn_fixture)
    )

    adapter = NewYorkAdapter(law_ids=["PEN", "EDN"], api_key="test-key")
    doc = adapter.fetch()

    assert len(doc.nodes) == 8  # 4 nodes per law chapter x 2 chapters
    assert len(doc.statute_versions) == 4


@respx.mock
def test_fetch_law_uses_each_nodes_own_active_date():
    """Two sections amended on different dates must get different
    effective_date values -- not the query date or today's date for both."""
    fixture = _pen_tree_fixture()
    fixture["result"]["documents"]["documents"]["items"][0]["documents"]["items"][0]["activeDate"] = "2010-06-01"
    fixture["result"]["documents"]["documents"]["items"][0]["documents"]["items"][1]["activeDate"] = "2022-03-15"
    respx.get("https://legislation.nysenate.gov/api/3/laws/PEN").mock(
        return_value=httpx.Response(200, json=fixture)
    )

    client = NySenateClient(api_key="test-key")
    doc = fetch_law(client, "PEN")

    dates = sorted(v.effective_date for v in doc.statute_versions)
    assert dates == [date(2010, 6, 1), date(2022, 3, 15)]


@respx.mock
def test_list_laws_handles_dict_result_with_items():
    respx.get("https://legislation.nysenate.gov/api/3/laws").mock(
        return_value=httpx.Response(
            200, json={"success": True, "result": {"items": [{"lawId": "PEN"}, {"lawId": "EDN"}]}}
        )
    )
    client = NySenateClient(api_key="test-key")
    laws = client.list_laws()
    assert [law["lawId"] for law in laws] == ["PEN", "EDN"]


@respx.mock
def test_list_laws_handles_bare_list_result():
    """The envelope shape wasn't confirmed live -- guard against the API
    returning `result` as a bare list instead of {"items": [...]}."""
    respx.get("https://legislation.nysenate.gov/api/3/laws").mock(
        return_value=httpx.Response(200, json={"success": True, "result": [{"lawId": "PEN"}]})
    )
    client = NySenateClient(api_key="test-key")
    laws = client.list_laws()
    assert [law["lawId"] for law in laws] == ["PEN"]


@respx.mock
def test_get_document_fetches_single_section():
    respx.get("https://legislation.nysenate.gov/api/3/laws/PEN/1.00").mock(
        return_value=httpx.Response(
            200, json={"success": True, "result": {"locationId": "1.00", "text": "Short title text."}}
        )
    )
    client = NySenateClient(api_key="test-key")
    doc = client.get_document("PEN", "1.00")
    assert doc["text"] == "Short title text."


def test_normalize_text_converts_literal_backslash_n_to_real_newline():
    """Regression: the real NY Senate API's `text` field contains literal
    two-character "\\n" sequences in place of real line breaks (confirmed
    live, PEN Section 40.00, flagged by a frontend data-quality report
    after the first real ingestion) -- not something json.loads() would
    produce from a correctly-escaped newline, which this test's own literal
    confirms: a Python source string written as "a\\\\nb" is the four
    characters a, backslash, n, b (no real newline anywhere), exactly
    mirroring what json.loads() hands back for the real API's payload."""
    literal_backslash_n = "a\\nb"
    assert "\n" not in literal_backslash_n  # sanity: no real newline here
    assert literal_backslash_n == "a\\nb"

    normalized = _normalize_text(literal_backslash_n)
    assert normalized == "a\nb"
    assert "\\n" not in normalized


@respx.mock
def test_fetch_law_normalizes_literal_backslash_n_in_raw_text():
    fixture = _pen_tree_fixture()
    fixture["result"]["documents"]["documents"]["items"][0]["documents"]["items"][0]["text"] = (
        "Section text with a literal escape\\nacross two lines."
    )
    respx.get("https://legislation.nysenate.gov/api/3/laws/PEN").mock(
        return_value=httpx.Response(200, json=fixture)
    )

    client = NySenateClient(api_key="test-key")
    doc = fetch_law(client, "PEN")

    raw_text = doc.statute_versions[0].raw_text
    assert "\\n" not in raw_text
    assert "\n" in raw_text
    assert raw_text == "Section text with a literal escape\nacross two lines."


def test_adapter_requires_api_key(monkeypatch):
    monkeypatch.delenv("NY_SENATE_API_KEY", raising=False)
    from state_ingestion import config as config_module

    monkeypatch.setattr(config_module.settings, "ny_senate_api_key", "", raising=False)

    with pytest.raises(Exception):
        NySenateClient(api_key=None)
