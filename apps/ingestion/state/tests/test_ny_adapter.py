import json
from datetime import date
from pathlib import Path

import httpx
import pytest
import respx

from state_ingestion.sources.ny.adapter import NewYorkAdapter
from state_ingestion.sources.ny.client import NySenateClient, fetch_law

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
    assert section_nodes[0].citation == "NY Penal Law Law § 1.00"
    assert section_nodes[0].heading == "Short title"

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

    fixture["result"]["documents"]["documents"][0]["documents"][0]["text"] += " AMENDED."
    respx.get("https://legislation.nysenate.gov/api/3/laws/PEN").mock(
        return_value=httpx.Response(200, json=fixture)
    )
    doc2 = fetch_law(client, "PEN")

    assert doc1.statute_versions[0].source_hash != doc2.statute_versions[0].source_hash


@respx.mock
def test_fetch_law_respects_as_of_date_param():
    respx.get(
        "https://legislation.nysenate.gov/api/3/laws/PEN",
        params={"date": "2020-01-01"},
    ).mock(return_value=httpx.Response(200, json=_pen_tree_fixture()))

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


def test_adapter_requires_api_key(monkeypatch):
    monkeypatch.delenv("NY_SENATE_API_KEY", raising=False)
    from state_ingestion import config as config_module

    monkeypatch.setattr(config_module.settings, "ny_senate_api_key", "", raising=False)

    with pytest.raises(Exception):
        NySenateClient(api_key=None)
