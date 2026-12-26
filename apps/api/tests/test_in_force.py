"""A law's own words say when it starts or stops applying. The heading and text
shapes below are copied from state codes."""
from datetime import date, timedelta

import pytest

from app.services.in_force import TAIL, stated_dates
from tests.factories import make_code_node, make_jurisdiction, make_statute_version

SOON = date.today() + timedelta(days=30)
PAST = date.today() - timedelta(days=30)


def words(day: date) -> str:
    return f"{day:%B} {day.day}, {day.year}"


@pytest.mark.parametrize(
    "heading, text, starts, ends",
    [
        ("Meal periods", "(a) An employer shall.\n\n(h) This section shall become operative on January 1, 2027.", date(2027, 1, 1), None),
        ("Meal periods", "(a) Rule. (i) This section shall remain in effect only until January 1, 2027, and as of that date is repealed.", None, date(2027, 1, 1)),
        ("Fees [Effective until Jan. 1, 2027]", "The fee is $5.", None, date(2027, 1, 1)),
        ("Fees (Effective July 1, 2027)", "The fee is $6.", date(2027, 7, 1), None),
        # About one part, on a condition, or about something else: left alone.
        ("Fees", "(a) Subdivision (b) shall become operative on January 1, 2027.", None, None),
        ("Fees", "This section shall become operative on January 1, 2027, if the voters approve.", None, None),
        ("Fees", "A permit shall remain in effect until January 1, 2027.", None, None),
        ("Fees", "This section takes effect on February 31, 2027.", None, None),
        (None, "", None, None),
    ],
)
def test_reads_only_plain_statements_about_the_whole_section(heading, text, starts, ends):
    assert tuple(stated_dates(heading, text)) == (starts, ends)


def test_a_long_law_is_read_at_its_end():
    text = "Rule.\n" + "Words about something else. " * TAIL + "\n(z) This section shall become operative on January 1, 2027."
    assert stated_dates(None, text).starts == date(2027, 1, 1)


def _now_and_next(db):
    j = make_jurisdiction(db, level="state", name="California", abbreviation="CA")
    nodes = []
    for order, ending in ((1, f"This section shall become operative on {words(SOON)}."), (2, f"This section shall remain in effect only until {words(SOON)}, and as of that date is repealed.")):
        node = make_code_node(db, j, citation="Cal. Twin Code § 7", heading="Twinrulezz breaks", sort_order=order)
        make_statute_version(db, node, raw_text=f"(a) Twinrulezz breaks are due.\n(b) {ending}", source_hash=str(order))
        nodes.append(node)
    return nodes


def test_law_page_gives_the_dates_and_names_its_twin(client, db_session):
    coming, now = _now_and_next(db_session)
    body = client.get(f"/statute/{coming.id}").json()
    assert body["current_version"]["stated_start"] == SOON.isoformat()
    assert [(s["id"], s["stated_end"]) for s in body["same_citation"]] == [(str(now.id), SOON.isoformat())]


def test_same_number_in_another_state_or_an_older_copy_is_not_a_twin(client, db_session):
    here = make_code_node(db_session, make_jurisdiction(db_session, name="A", abbreviation="AA"), citation="Code § 1")
    make_statute_version(db_session, here)
    there = make_code_node(db_session, make_jurisdiction(db_session, name="B", abbreviation="BB"), citation="Code § 1")
    make_statute_version(db_session, there, source_hash="b")
    gone = make_code_node(db_session, here.jurisdiction, citation="Code § 1", sort_order=2)
    make_statute_version(db_session, gone, end_date=PAST, source_hash="c")
    assert client.get(f"/statute/{here.id}").json()["same_citation"] == []


def test_search_puts_the_law_in_force_before_its_later_twin(client, db_session):
    coming, now = _now_and_next(db_session)
    hits = client.get("/search", params={"q": "twinrulezz breaks"}).json()["results"]
    assert [h["code_node"]["id"] for h in hits] == [str(now.id), str(coming.id)]
    assert (hits[0]["stated_end"], hits[1]["stated_start"]) == (SOON.isoformat(), SOON.isoformat())
    assert hits[0]["score"] > hits[1]["score"]
