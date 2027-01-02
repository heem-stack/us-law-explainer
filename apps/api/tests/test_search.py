import pytest

from app.services.query import landmarks, parse
from app.services.search import hybrid_search
from app.services.spelling import mend
from app.services.state_citations import read_state_citation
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
    said = parse("can police search my car", NAMES).said
    assert landmarks(said, None) == ["u.s. const. amend. iv"]
    assert landmarks(said, "Texas") == []
    assert landmarks(parse("canada goose hunting", NAMES).said, None) == []  # "ada" only as a whole word


def test_california_leads_with_the_section_people_ask_for(db_session):
    j = make_jurisdiction(db_session, level="state", name="California")
    _law(db_session, j, "Cal. Civ. Code § 1950.5", "Hiring of Real Property", "Security for a rental agreement.")
    _law(db_session, j, "Cal. Gov't Code § 16533", "Security deposit", "A security deposit.")
    assert _citations(db_session, "security deposit California")[0] == "Cal. Civ. Code § 1950.5"
    assert _citations(db_session, "security deposit", jurisdiction_id=j.id)[0] == "Cal. Civ. Code § 1950.5"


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


@pytest.mark.parametrize(
    "query, citation",
    [
        ("RCW 9A.32.030", "wash. rev. code § 9a.32.030"),
        ("A.R.S. § 13-1105(A)", "ariz. rev. stat. § 13-1105"),
        ("OCGA 16-5-1", "o.c.g.a. § 16-5-1"),
        ("M.G.L. c. 265 § 1", "mass. gen. laws ch. 265, § 1"),
        ("302.321 RSMo", "mo. rev. stat. § 302.321"),
        ("18 V.S.A. § 4230", "vt. stat. ann. tit. 18, § 4230"),
        ("21 O.S. § 1289.25", "okla. stat. tit. 21, § 1289.25"),
        ("18 Pa.C.S.A. § 3929", "18 pa. c.s. § 3929"),
        ("26 M.R.S. § 637", "me. rev. stat. tit. 26, § 637"),
        ("work 40 hrs 2 days a week", None),
        ("18 USC 1001", None),
    ],
)
def test_a_states_own_short_names_are_read(query, citation):
    assert (read_state_citation(query) or (None, None))[1] == citation


def test_a_short_name_finds_that_states_law_and_no_other(db_session):
    for name, citation in (("Arizona", "Ariz. Rev. Stat. § 13-1105"), ("Nebraska", "Neb. Rev. Stat. § 13-1105")):
        _law(db_session, make_jurisdiction(db_session, level="state", name=name), citation, "A heading", "A rule.",
             section_number="13-1105")
    assert _citations(db_session, "A.R.S. 13-1105") == ["Ariz. Rev. Stat. § 13-1105"]
    assert _citations(db_session, "A.R.S. 13-9999") == []
    assert _citations(db_session, "ARS 13-11") == []


@pytest.mark.parametrize(
    "query, place",
    [
        ("dui laws in tx", "Texas"),
        ("eviction in or", None),
        ("la casa", None),
        ("nj eviction", "New Jersey"),
        ("move to pa", None),
        ("dui in pa?", "Pennsylvania"),
        ("VA disability benefits", None),
        ("burglary VA", "Virginia"),
    ],
)
def test_a_state_code_in_small_letters_counts_when_it_is_clear(query, place):
    assert parse(query, [*NAMES, "New Jersey", "Pennsylvania", "Louisiana", "Virginia"]).jurisdiction == place


def test_a_typing_slip_is_mended_and_said(client, db_session, laws):
    body = client.get("/search", params={"q": "unlawful detaner"}).json()
    assert body["searched_for"] == "unlawful detainer"
    assert [r["citation"] for r in body["results"]][:1] == ["Search. Prop. Code § 9.1"]
    assert client.get("/search", params={"q": '"unlawful detaner"'}).json()["searched_for"] is None


def test_a_word_many_laws_use_is_not_a_slip(db_session):
    j = make_jurisdiction(db_session, name="Oldland")
    assert mend(db_session, "evicton") == "eviction"
    for n in range(20):
        _law(db_session, j, f"Old. Code § {n}", "Evicton", "An evicton is an old thing.")
    assert mend(db_session, "evicton") == "evicton"


def test_the_answer_says_which_place_the_search_named(client, laws):
    assert client.get("/search", params={"q": "widgets in Searchland"}).json()["named_place"] == "Searchland"
    assert client.get("/search", params={"q": "widgets"}).json()["named_place"] is None


def test_a_passage_from_the_middle_says_so(db_session):
    j = make_jurisdiction(db_session, name="Longland")
    _law(db_session, j, "Long. Code § 1", "Fences", "Opening words. " + "Filler sentence here. " * 80 + "A zebra needs a fence.")
    assert hybrid_search(db_session, "zebra fence")[0]["snippet"].startswith("...")
    assert hybrid_search(db_session, "Long. Code § 1")[0]["snippet"].startswith("Opening words.")


def test_a_citation_that_ends_in_a_note_is_still_found(db_session):
    j = make_jurisdiction(db_session, name="Oklahoma")
    _law(db_session, j, "Okla. Stat. tit. 47, § 11-901 (Rule 2)", "Reckless driving", "No one may drive recklessly.")
    _law(db_session, j, "Okla. Stat. tit. 47, § 11-955", "Towing", "See section 11-902.")

    assert _citations(db_session, "Okla. Stat. tit. 47, § 11-901") == ["Okla. Stat. tit. 47, § 11-901 (Rule 2)"]
    assert _citations(db_session, "Okla. Stat. tit. 47, § 11-902") == []


@pytest.mark.parametrize("query, state, citation", [
    ("WAC 296-155-716", "Washington", "wash. admin. code § 296-155-716"),
    ("what does WAC 296-155-716(2) say", "Washington", "wash. admin. code § 296-155-716"),
    ("Washington Administrative Code 296-155-716", "Washington", "wash. admin. code § 296-155-716"),
    ("NAC 449.364", "Nevada", "nev. admin. code § 449.364"),
    ("1 NAC 2-001", "Nebraska", "1 nac 2-001"),
    ("441 IAC 78.16", "Iowa", "iowa admin. code r. 441-78.16"),
    ("410 IAC 1-2-3", "Indiana", "410 iac 1-2-3"),
    ("329 IAC 3.1-4-11", "Indiana", "329 iac 3.1-4-11"),
    ("128 NAC 20b-590", "Nebraska", "128 nac 20b-590"),
    ("110 NAC 10", "Nebraska", "110 nac 10"),
    ("Mich. Admin. Code R 285.610.1", "Michigan", "mich. admin. code r 285.610.1"),
    ("7 DE Admin. Code Part 122", "Delaware", "7 del. admin. code part 122"),
    ("N.D.A.C. 33.1-24-05-532", "North Dakota", "n.d. admin. code § 33.1-24-05-532"),
    ("ARSD 20:14:10:07", "South Dakota", "s.d. admin. r. 20:14:10:07"),
    ("LAC 33:V.5117.A", "Louisiana", "la. admin. code tit. 33:v.5117"),
    ("18 AAC 60.200(b)", "Alaska", "alaska admin. code tit. 18 aac 60.200"),
    ("17 CAR 350-302", "Arkansas", "17 car § 350-302"),
    ("103 KAR 8:160", "Kentucky", "103 kar 8:160"),
    ("K.A.R. 28-1-2", "Kansas", "kan. admin. regs. § 28-1-2"),
    ("Rule 64B8-9.007, F.A.C.", "Florida", "fla. admin. code r. 64b8-9.007"),
    ("IDAPA 16.03.09.010.02", "Idaho", "idaho admin. code r. 16.03.09.010"),
    ("ARM 37.104.101", "Montana", "mont. admin. r. 37.104.101"),
    ("UAC R1-2-1", "Utah", "utah admin. code r. r1-2-1"),
    ("Mich Admin Code R 325.1001", "Michigan", "mich. admin. code r 325.1001"),
    ("10 C.S.R. 10-6.020", "Missouri", "10 csr 10-6.020"),
    ("47 CSR 9-5", "West Virginia", "w. va. code r. § 47-9-5"),
    ("216 RICR 40-05-27.5", "Rhode Island", "216-ricr-40-05-27.5"),
    ("12 VAC 5-410-10", "Virginia", "12vac5-410-10"),
    ("7 DE Admin. Code 1101", "Delaware", "7 del. admin. code 1101"),
    ("Minnesota Rules, part 7035.0300", "Minnesota", "minn. r. 7035.0300"),
    ("S.C. Reg. 61-105", "South Carolina", "s.c. code ann. regs. 61-105"),
])
def test_state_rules_are_read_by_their_short_names(query, state, citation):
    assert read_state_citation(query) == (state, citation)


@pytest.mark.parametrize("query", ["I broke my arm 2.5 years ago", "240 VAC 10-20 outlet", "fac 40 hours", "2 car 10-20 accident"])
def test_everyday_words_are_not_state_rules(query):
    assert read_state_citation(query) is None
