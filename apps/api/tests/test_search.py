import pytest

from app.services.query import parse
from app.services.search import hybrid_search
from tests.factories import make_code_node, make_jurisdiction, make_statute_version

NAMES = ["United States", "California", "Texas", "New York", "West Virginia", "Virginia", "Oregon"]


@pytest.mark.parametrize(
    "query, citation",
    [
        ("18 USC 1001", "18 u.s.c. § 1001"),
        ("what does 18 U.S.C. section 1001 say", "18 u.s.c. § 1001"),
        ("42 U.S.C. § 1395w-4", "42 u.s.c. § 1395w-4"),
        ("42 USC 2000e–2", "42 u.s.c. § 2000e-2"),
        ("29 cfr 1910.134", "29 c.f.r. § 1910.134"),
        ("what is the 2nd amendment", "u.s. const. amend. ii"),
        ("fourteenth amendment", "u.s. const. amend. xiv"),
        ("Twenty fifth amendment", "u.s. const. amend. xxv"),
        ("Cal. Penal Code 187", "cal. penal code § 187"),
        ("Cal. Penal Code § 187", "cal. penal code § 187"),
        ("Texas Constitution article 1 section 8", "tex. const. art. 1, § 8"),
        ("article 1, section 7 of the California constitution", "cal. const. art. i, § 7"),
        ("Oregon Constitution art. XI-A sec. 1", "or. const. art. xi-a, § 1"),
        ("US constitution article 1 section 8", "u.s. const. art. i, § 8"),
    ],
)
def test_citations_are_understood_however_they_are_typed(query, citation):
    assert citation in parse(query, NAMES).citations


@pytest.mark.parametrize(
    "query, place",
    [
        ("can my landlord evict me in Texas", "Texas"),
        ("west virginia hunting license", "West Virginia"),
        ("TX eviction", "Texas"),
        ("New York's tenant law", "New York"),
        ("dogs or cats", None),
        ("DOGS IN PARKS AND THE LIKE OR ME", None),
    ],
)
def test_a_place_named_in_the_query_is_found(query, place):
    assert parse(query, NAMES).jurisdiction == place


def _law(db, jurisdiction, citation, heading, body, **kwargs):
    node = make_code_node(db, jurisdiction, citation=citation, heading=heading)
    for key, value in kwargs.items():
        setattr(node, key, value)
    db.flush()
    return make_statute_version(db, node, raw_text=body)


@pytest.fixture()
def laws(db_session):
    j = make_jurisdiction(db_session, name="Searchland")
    other = make_jurisdiction(db_session, name="Otherland")
    for n in range(1, 40):
        _law(db_session, j, f"Search. Example Code § {n}", f"Example rule {n}", "An example rule about widgets.",
             section_number=str(n))
    _law(db_session, j, "Search. Prop. Code § 9.1", "Unlawful detainer", "A lessor may recover possession.")
    _law(db_session, j, "Search. Prop. Code § 9.2", "Swimming pools", "Pools need a fence. A tenant may use the pool.")
    _law(db_session, other, "Other. Code § 1", "Example rule 1", "An example rule about widgets.", section_number="1")
    return j, other


def _citations(db, query, **kwargs):
    return [r["citation"] for r in hybrid_search(db, query, **kwargs)]


def test_exact_citation_comes_first_and_alone(db_session, laws):
    assert _citations(db_session, "Search. Example Code § 1") == ["Search. Example Code § 1"]


def test_section_number_needs_the_other_words_to_fit(db_session, laws):
    assert _citations(db_session, "Searchland example code 12") == ["Search. Example Code § 12"]
    assert "Search. Example Code § 18" not in _citations(db_session, "can an 18 year old swim in Searchland", limit=5)


def test_nonsense_finds_nothing(db_session, laws):
    assert _citations(db_session, "zzzqqq") == []
    assert _citations(db_session, "what is the law") == []


def test_everyday_words_find_the_legal_term(db_session, laws):
    j, _ = laws
    assert _citations(db_session, "can my landlord kick me out", jurisdiction_id=j.id)[0] == "Search. Prop. Code § 9.1"


def test_or_quotes_and_exclusion(db_session, laws):
    j, _ = laws
    both = _citations(db_session, '"unlawful detainer" OR "swimming pools"', jurisdiction_id=j.id)
    assert set(both) == {"Search. Prop. Code § 9.1", "Search. Prop. Code § 9.2"}
    assert _citations(db_session, "pool -tenant", jurisdiction_id=j.id) == []


def test_offset_pages_do_not_overlap(db_session, laws):
    j, _ = laws
    pages = [_citations(db_session, "widgets", limit=10, offset=o, jurisdiction_id=j.id) for o in (0, 10, 20, 30, 40)]
    flat = [c for page in pages for c in page]
    assert len(flat) == len(set(flat)) == 39


def test_a_federal_citation_we_do_not_hold_finds_nothing(db_session, laws):
    """It used to fall through to any law sharing the words or the number."""
    assert _citations(db_session, "18 USC 9") == []
    assert _citations(db_session, "18 U.S.C. § 1001") == []


def test_a_well_known_federal_law_leads_unless_a_place_is_chosen():
    assert parse("can police search my car", NAMES).landmarks == ["u.s. const. amend. iv"]
    assert parse("canada goose hunting", NAMES).landmarks == []  # "ada" only as a whole word


def test_the_first_page_is_the_same_whatever_page_follows(db_session, laws):
    """With no jurisdiction chosen, deeper pages run more steps and results are
    spread across places; neither may reorder what was already shown."""
    whole = _citations(db_session, "example rule", limit=40)
    paged = [c for o in range(0, 40, 4) for c in _citations(db_session, "example rule", limit=4, offset=o)]
    assert paged == whole and len(whole) == 40


def test_place_in_query_limits_results(db_session, laws):
    assert _citations(db_session, "widgets in Otherland") == ["Other. Code § 1"]


@pytest.mark.parametrize("query", ["'", "a & b | !", "((", '"unclosed', "\\", "-", "%", "§", "OR", "x" * 5000, "don't :* <-> y"])
def test_odd_input_never_errors(db_session, laws, query):
    hybrid_search(db_session, query)
