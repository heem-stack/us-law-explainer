from datetime import date, timedelta

from app.services.main_laws import STATE_LAWS
from app.services.topic_directory import FEDERAL_LAWS, FOLDED, GROUPS, NOTES, TOPICS, citations_of
from tests.factories import make_code_node, make_jurisdiction, make_statute_version


def test_every_topic_search_knows_has_one_page_and_every_page_has_laws():
    listed = [(title, name) for topics in GROUPS.values() for title, name in topics]
    names = [name for _, name in listed if name]
    assert len(names) == len(set(names))
    assert set(names) | FOLDED.keys() == STATE_LAWS.keys()
    assert len(TOPICS) == len(listed), "two titles make the same address"
    assert FEDERAL_LAWS.keys() | NOTES.keys() <= {title for title, _ in listed}
    assert all(citations_of(topic) for topic in TOPICS)


def _hold(db, place, citation, **kwargs):
    node = make_code_node(db, place, citation=citation, heading=kwargs.pop("heading", "Overtime"))
    make_statute_version(db, node, source_hash=f"{citation}{node.id}", **kwargs)
    return node


def test_topic_page_lists_what_we_hold_federal_first(client, db_session):
    us = make_jurisdiction(db_session)
    ca = make_jurisdiction(db_session, level="state", name="California", abbreviation="CA")
    main, *_ = STATE_LAWS["overtime"]["California"]
    later = date.today() + timedelta(days=30)
    _hold(db_session, ca, main, raw_text=f"This section shall become operative on {later:%B} {later.day}, {later.year}.")
    now = _hold(db_session, ca, main)
    federal = _hold(db_session, us, "29 U.S.C. § 207")
    _hold(db_session, us, main)  # another place's law under the same number is not California's

    body = client.get("/topics/overtime").json()
    assert (body["title"], body["group"]) == ("Overtime", "Work and pay")
    assert [(p["place"], [law["id"] for law in p["laws"]]) for p in body["places"]] == [
        ("United States", [str(federal.id)]), ("California", [str(now.id)])
    ]


def test_topics_are_listed_and_an_unknown_one_is_not_found(client):
    groups = client.get("/topics").json()
    assert sum(len(g["topics"]) for g in groups) == len(TOPICS)
    assert client.get("/topics/nope").status_code == 404
