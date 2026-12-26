import numpy as np
import pytest
from sqlalchemy import text

from app.services import meaning
from app.services.query import parse
from app.services.search import hybrid_search
from scripts.build_meaning import build
from tests.factories import make_code_node, make_jurisdiction, make_statute_version

LAWS = {
    "Test Code § 1": ("Unlawful detainer", "A lessee who holds over after the lease ends may be evicted by summary process."),
    "Test Code § 2": ("Fishing licenses", "No person may fish without a license."),
    "Test Code § 3": ("Apartment landlord registry", "The clerk shall keep a list of every apartment landlord."),
    "Test Code § 4": ("Boilers", "Steam boilers shall be inspected every year."),
}


def _fill(db):
    return build(db.connection().connection.driver_connection)


@pytest.fixture()
def place(db_session):
    jurisdiction = make_jurisdiction(db_session, name="Meaningland", level="state")
    for citation, (heading, body) in LAWS.items():
        node = make_code_node(db_session, jurisdiction, citation=citation, heading=heading)
        make_statute_version(db_session, node, raw_text=body)
    return jurisdiction


def _found(db, query, place):
    return [r["citation"] for r in hybrid_search(db, query, jurisdiction_id=place.id)]


def test_the_model_puts_like_with_like():
    question, evict, fish = meaning.embed(["throw a renter out of their home", "eviction of a tenant", "fishing season"])
    assert question @ evict > question @ fish
    assert np.isclose(np.linalg.norm(evict), 1)
    assert not meaning.embed([""]).any()


def test_a_law_that_says_it_in_other_words_is_found_once_the_table_is_filled(db_session, place):
    query = "apartment landlord evicting someone"
    before = _found(db_session, query, place)
    _fill(db_session)
    after = _found(db_session, query, place)
    assert "Test Code § 1" not in before
    assert "Test Code § 1" in after


def test_meaning_answers_alone_only_for_a_real_question(db_session, place):
    _fill(db_session)
    assert _found(db_session, "caught trout without a permit", place)[0] == "Test Code § 2"
    for query in ("zzzqqq", "zzzqqq xkqz blorpfnord wibbly", "hello"):
        assert _found(db_session, query, place) == []


@pytest.mark.parametrize("query", ['"apartment landlord"', "apartment -fishing", "apartment OR boilers", "Test Code § 2"])
def test_a_search_for_exact_words_is_left_to_the_words(db_session, place, monkeypatch, query):
    monkeypatch.setattr(meaning, "closest_first", lambda *a: pytest.fail("searched by meaning"))
    assert _found(db_session, query, place)


def test_the_place_is_not_part_of_the_question():
    assert parse("can my landlord evict me in Texas", ["Texas"]).question == "can my landlord evict me"


def test_filling_again_adds_only_what_is_new_and_drops_what_was_replaced(db_session, place):
    _fill(db_session)
    assert _fill(db_session) == (0, 0)
    node = db_session.execute(text("SELECT id FROM code_node WHERE citation = 'Test Code § 4'")).scalar()
    db_session.execute(text("DELETE FROM statute_version WHERE code_node_id = :n"), {"n": node})
    node = make_code_node(db_session, place, citation="Test Code § 5", heading="Bees")
    make_statute_version(db_session, node, raw_text="Hives shall be registered.")
    assert _fill(db_session) == (1, 1)
