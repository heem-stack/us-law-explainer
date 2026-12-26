"""What a reader's page needs from the API: titles and chapters are pages,
rulings survive a new version of the text, one level of the code at a time,
paging, and topic search."""

from datetime import date, timedelta

import pytest

from app.models import CitationEdge, LawSource
from app.services.topics import TOPIC_QUERIES
from tests.factories import make_code_node, make_impact, make_jurisdiction, make_statute_version, make_summary


def test_title_is_a_page_without_text(client, db_session):
    j = make_jurisdiction(db_session)
    title = make_code_node(db_session, j, node_type="title", citation="Title 1")
    chapter = make_code_node(db_session, j, node_type="chapter", citation="Chapter 2", parent_id=title.id)
    body = client.get(f"/statute/{chapter.id}").json()
    assert body["current_version"] is None
    assert body["plain_language_summary"] is None
    assert [a["citation"] for a in body["ancestors"]] == ["Title 1"]
    assert body["jurisdiction"]["name"] == "United States"


def test_law_without_a_reviewed_summary_still_returns_its_text(client, db_session):
    node = make_code_node(db_session, make_jurisdiction(db_session))
    make_summary(db_session, make_statute_version(db_session, node), summary_text="an unreviewed draft")
    response = client.get(f"/statute/{node.id}")
    assert response.json()["current_version"]["raw_text"] == "Test statute text for fixtures."
    assert response.json()["plain_language_summary"] is None
    assert "unreviewed draft" not in response.text


def _law_with_two_versions(db):
    node = make_code_node(db, make_jurisdiction(db), citation="Versioned § 1")
    old = make_statute_version(
        db, node, effective_date=date(2000, 1, 1), end_date=date(2020, 1, 1), status="superseded",
        raw_text="oldwordingqq", source_hash="old",
    )
    new = make_statute_version(
        db, node, effective_date=date(2020, 1, 1), raw_text="newwordingqq", source_hash="new"
    )
    return node, old, new


def test_strike_down_survives_a_new_version_of_the_text(client, db_session):
    node, old, _ = _law_with_two_versions(db_session)
    make_impact(db_session, old, verification_status="human_verified", case_name="Old v. Text")
    make_impact(db_session, old, verification_status="ai_candidate", case_name="Unverified v. Case")

    detail = client.get(f"/statute/{node.id}")
    assert [(t["case_name"], t["applies_to_current_version"]) for t in detail.json()["judicial_treatment"]] == [
        ("Old v. Text", False)
    ]
    hit = client.get("/search", params={"q": "newwordingqq"}).json()["results"][0]
    assert hit["judicial_treatment"][0]["case_name"] == "Old v. Text"
    assert "Unverified v. Case" not in detail.text


def test_earlier_version_can_be_opened(client, db_session):
    node, old, _ = _law_with_two_versions(db_session)
    earlier = client.get(f"/statute/{node.id}", params={"version": str(old.id)}).json()
    assert (earlier["current_version"]["raw_text"], earlier["is_current"]) == ("oldwordingqq", False)
    assert client.get(f"/statute/{node.id}").json()["is_current"] is True


def test_version_of_another_law_is_not_found(client, db_session):
    node, _, _ = _law_with_two_versions(db_session)
    other = make_statute_version(db_session, make_code_node(db_session, make_jurisdiction(db_session)))
    assert client.get(f"/statute/{node.id}", params={"version": str(other.id)}).status_code == 404


def test_reviewer_names_and_internal_notes_are_not_public(client, db_session):
    node = make_code_node(db_session, make_jurisdiction(db_session))
    version = make_statute_version(db_session, node)
    make_summary(db_session, version, human_reviewed=True, reviewed_by="Pat Reviewer")
    make_impact(
        db_session, version, verification_status="human_verified", reviewed_by="Pat Reviewer", notes="internal note"
    )
    text = client.get(f"/statute/{node.id}").text
    assert "Pat Reviewer" not in text and "internal note" not in text


def test_related_laws_run_both_ways(client, db_session):
    j = make_jurisdiction(db_session)
    a, b = (make_code_node(db_session, j, citation=c) for c in ("A § 1", "B § 2"))
    db_session.add(CitationEdge(from_node_id=a.id, to_node_id=b.id, edge_type="references"))
    db_session.flush()
    pick = lambda n: [(r["citation"], r["direction"]) for r in client.get(f"/statute/{n.id}").json()["related_laws"]]
    assert pick(a) == [("B § 2", "outgoing")]
    assert pick(b) == [("A § 1", "incoming")]


def test_code_can_be_read_one_level_at_a_time(client, db_session):
    j = make_jurisdiction(db_session)
    title = make_code_node(db_session, j, node_type="title", citation="Title 1")
    for i in range(5):
        make_code_node(db_session, j, citation=f"§ {i}", sort_order=i, parent_id=title.id)
    url = f"/jurisdiction/{j.id}/code"
    top = client.get(url, params={"depth": 1}).json()
    assert [(n["citation"], n["has_children"], n["children"]) for n in top] == [("Title 1", True, [])]
    page = client.get(url, params={"parent": str(title.id), "limit": 2, "offset": 2}).json()
    assert [(n["citation"], n["has_children"]) for n in page] == [("§ 2", False), ("§ 3", False)]


def test_jurisdictions_say_whether_any_law_is_loaded(client, db_session):
    full = make_jurisdiction(db_session, level="state", name="Full State")
    make_jurisdiction(db_session, level="state", name="Empty State")
    make_code_node(db_session, full)
    has_laws = {j["name"]: j["has_laws"] for j in client.get("/jurisdictions").json()}
    assert (has_laws["Full State"], has_laws["Empty State"]) == (True, False)


def test_search_pages_do_not_overlap(client, db_session):
    j = make_jurisdiction(db_session)
    for i in range(5):
        make_statute_version(
            db_session, make_code_node(db_session, j, citation=f"P § {i}"), raw_text="pagingwordqq " * (i + 1)
        )
    params = {"q": "pagingwordqq", "limit": 2, "jurisdiction": str(j.id)}
    pages = [client.get("/search", params={**params, "offset": o}).json() for o in (0, 2, 4)]
    assert [p["has_more"] for p in pages] == [True, True, False]
    assert len({r["citation"] for p in pages for r in p["results"]}) == 5
    assert pages[0]["results"][0]["jurisdiction"]["id"] == str(j.id)


@pytest.mark.parametrize("topic", TOPIC_QUERIES)
def test_every_topic_finds_a_law_that_uses_its_words(client, db_session, topic):
    word = TOPIC_QUERIES[topic].split(" OR ")[0].strip('"')
    j = make_jurisdiction(db_session, level="state", name="Topic State")
    make_statute_version(
        db_session, make_code_node(db_session, j, citation="T § 1"), raw_text=f"A rule about {word} here."
    )
    body = client.get("/search", params={"topic": topic, "jurisdiction": str(j.id)}).json()
    assert [r["citation"] for r in body["results"]] == ["T § 1"]


@pytest.mark.parametrize("params", [{}, {"q": "a", "topic": "work"}, {"topic": "nonsense"}, {"q": "x" * 301}])
def test_search_rejects_unclear_requests(client, params):
    assert client.get("/search", params=params).status_code == 422


def test_a_text_that_has_not_taken_effect_is_not_the_current_one(client, db_session):
    node = make_code_node(db_session, make_jurisdiction(db_session))
    starts = date.today() + timedelta(days=30)
    make_statute_version(db_session, node, end_date=starts, status="amended", raw_text="today", source_hash="a")
    make_statute_version(db_session, node, effective_date=starts, raw_text="next month", source_hash="b")
    shown = client.get(f"/statute/{node.id}").json()["current_version"]
    assert (shown["raw_text"], shown["status"]) == ("today", "active")


def test_a_repeal_that_has_happened_is_reported(client, db_session):
    node = make_code_node(db_session, make_jurisdiction(db_session))
    make_statute_version(db_session, node, end_date=date.today(), status="repealed")
    assert client.get(f"/statute/{node.id}").json()["current_version"]["status"] == "repealed"


def test_text_comes_with_its_source_and_credit(client, db_session):
    db_session.add(LawSource(id="t", name="Test edition", publisher="P", is_official=False, url="https://x.test",
                             license="CC BY 4.0", attribution="Credit P", retrieved_on=date(2026, 1, 2)))
    db_session.flush()
    node = make_code_node(db_session, make_jurisdiction(db_session))
    make_statute_version(db_session, node, source_id="t", raw_text="creditedwordqq")
    version = client.get(f"/statute/{node.id}").json()["current_version"]
    assert (version["effective_date_basis"], version["source"]["attribution"]) == ("as_of_copy", "Credit P")
    assert version["source"]["is_official"] is False
    hit = client.get("/search", params={"q": "creditedwordqq"}).json()["results"][0]
    assert hit["attribution"] == "Credit P"


def test_the_constitution_is_listed_before_laws_and_laws_before_regulations(client, db_session):
    j = make_jurisdiction(db_session)
    for order, (scope, citation) in enumerate((("cfr", "1 C.F.R."), ("usc", "1 U.S.C."), ("const", "Constitution"))):
        make_code_node(db_session, j, node_type="title", citation=citation, source_identifier=f"{scope}:/x", sort_order=order)
    top = client.get(f"/jurisdiction/{j.id}/code", params={"depth": 1}).json()
    assert [n["citation"] for n in top] == ["Constitution", "1 U.S.C.", "1 C.F.R."]
