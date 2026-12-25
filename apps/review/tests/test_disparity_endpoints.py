"""End-to-end tests for the disparity data pages, through the real app and database."""
import pytest

from app.models import DemographicImpactAnnotation as Entry

LIST = "/review/disparity"
FORM = {
    "dimension": "gender", "finding_text": "A finding.", "source_name": "A source",
    "source_url": "https://example.com", "source_year": "2023", "population_studied": "Some people", "citation": "",
}
YAML_ENTRY = """
  - dimension: gender
    finding_text: "finding one"
    source_name: "Source One"
    source_url: "https://example.com/one"
    source_year: 2022
    population_studied: "population one"
"""


def upload(client, content, name="entries.yaml"):
    content = content if isinstance(content, bytes) else content.encode()
    return client.post(f"{LIST}/import", files={"file": (name, content)})


@pytest.fixture()
def entry(client, db_session):
    client.post(f"{LIST}/new", data=FORM)
    return db_session.query(Entry).one()


def test_create_without_a_law_is_flagged_on_the_list(client, db_session):
    response = client.post(f"{LIST}/new", data=FORM)
    assert response.status_code == 200 and "not shown publicly" in response.text
    row = db_session.query(Entry).one()
    assert row.code_node_id is None and row.added_by == "editor1"


def test_create_linked_by_citation(client, db_session, add_law):
    law = add_law()
    response = client.post(f"{LIST}/new", data={**FORM, "citation": "18 usc 1382"})
    assert db_session.query(Entry).one().code_node_id == law.code_node_id
    assert "18 U.S.C. § 1382" in response.text and "not shown publicly" not in response.text


@pytest.mark.parametrize(
    "change,message",
    [
        ({"source_year": "twenty"}, "Source year:"), ({"source_year": ""}, "Source year:"),
        ({"source_year": "1500"}, "Source year:"), ({"source_url": "example.com"}, "Source URL:"),
        ({"population_studied": " "}, "Population studied: this is required."),
        ({"citation": "99 U.S.C. § 1"}, "No law here has the citation"),
    ],
)
def test_mistakes_keep_what_was_typed(client, db_session, change, message):
    response = client.post(f"{LIST}/new", data={**FORM, "finding_text": "Kept & escaped", **change})
    assert response.status_code == 422 and "<form" in response.text and message in response.text
    assert "Kept &amp; escaped" in response.text
    assert '<option value="gender" selected' in response.text
    assert db_session.query(Entry).count() == 0


def test_citation_shared_by_several_laws_asks_which(client, db_session, add_law):
    add_law("Penal Code § 1", state="Texas")
    california = add_law("Penal Code § 1", state="California")
    data = {**FORM, "citation": "Penal Code § 1"}
    response = client.post(f"{LIST}/new", data=data)
    assert response.status_code == 422
    assert "Texas" in response.text and "California" in response.text
    client.post(f"{LIST}/new", data={**data, "code_node_id": str(california.code_node_id)})
    assert db_session.query(Entry).one().code_node_id == california.code_node_id


def test_edit(client, db_session, entry, add_law):
    law = add_law()
    assert "A finding." in client.get(f"{LIST}/{entry.id}/edit").text
    client.auth = ("editor2", "pw-two")
    client.post(f"{LIST}/{entry.id}/edit", data={**FORM, "finding_text": "New", "citation": "18 U.S.C. § 1382"})
    db_session.refresh(entry)
    assert entry.finding_text == "New" and entry.code_node_id == law.code_node_id
    assert entry.added_by == "editor1"

    response = client.post(f"{LIST}/{entry.id}/edit", data={**FORM, "source_year": "x", "source_name": "Typed"})
    assert response.status_code == 422 and "Typed" in response.text
    client.post(f"{LIST}/{entry.id}/edit", data=FORM)
    db_session.refresh(entry)
    assert entry.code_node_id is None


def test_edit_keeps_the_link_when_the_citation_is_shared(client, db_session, entry, add_law):
    add_law("Penal Code § 1", state="Texas")
    law = add_law("Penal Code § 1", state="California")
    entry.code_node_id = law.code_node_id
    db_session.commit()
    client.post(f"{LIST}/{entry.id}/edit", data={**FORM, "citation": "Penal Code § 1", "finding_text": "New"})
    db_session.refresh(entry)
    assert entry.finding_text == "New" and entry.code_node_id == law.code_node_id


def test_delete_asks_first(client, db_session, entry):
    url = f"{LIST}/{entry.id}/delete"
    page = client.get(url)
    assert page.status_code == 200 and "A finding." in page.text
    assert db_session.query(Entry).count() == 1
    client.post(url)
    db_session.expire_all()
    assert db_session.query(Entry).count() == 0
    assert client.post(url).status_code == 404


def test_import_shows_a_result_page(client, db_session, add_law):
    law = add_law()
    linked = YAML_ENTRY + '    citation: "18 U.S.C. § 1382"\n    added_by: "somebody else"\n'
    response = upload(client, "entries:" + YAML_ENTRY + linked)
    assert response.status_code == 200 and "<html" in response.text
    assert "2 entries were imported" in response.text and "1 of them" in response.text
    rows = db_session.query(Entry).all()
    assert {row.code_node_id for row in rows} == {None, law.code_node_id}
    assert {row.added_by for row in rows} == {"editor1"}


@pytest.mark.parametrize(
    "content,name,message",
    [
        ("entries:" + YAML_ENTRY + "  - dimension: age\n", "e.yaml", "Entry 2"),
        ("entries:" + YAML_ENTRY + '    citation: "99 U.S.C. § 1"\n', "e.yaml", "Entry 1"),
        ("entries:" + YAML_ENTRY + "    code_node_id: 00000000-0000-0000-0000-000000000000\n", "e.yaml", "Entry 1"),
        ("entries:\n  - just text\n", "e.yaml", "Entry 1"),
        ("entries: []", "e.yaml", "no entries"), ("entries:", "e.yaml", "list of entries"),
        ("entries:\n  - a: b\n  c: [unterminated\n", "e.YAML", "valid YAML"),
        ('{"entries": [ {', "e.json", "valid JSON"), (b"\xff\xfe\x00\x01", "e.json", "UTF-8"),
        (b" " * 2_000_001, "e.json", "too large"),
    ],
)
def test_bad_import_saves_nothing_and_says_why(client, db_session, content, name, message):
    response = upload(client, content, name)
    assert response.status_code == 422
    assert "<html" in response.text and "Nothing was imported" in response.text and message in response.text
    assert db_session.query(Entry).count() == 0
