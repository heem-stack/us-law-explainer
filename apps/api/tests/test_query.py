import pytest

from app.services.main_laws import IDEAS, STATE_LAWS, laws_for
from app.services.query import landmarks, parse
from app.services.topic_directory import TOPICS, citations_of


@pytest.mark.parametrize("raw, place", [
    ("eviction in Oregon, County of Washington", "Oregon"),
    ("eviction Washington County Oregon", "Oregon"),
    ("[MI] Can I keep my car registered in Illinois while living in Michigan?", "Michigan"),
    ("(Ohio) moved here from West Virginia", "Ohio"),
    ("dog bite West Virginia", "West Virginia"),
])
def test_the_place_they_are_in_wins_over_others_they_mention(raw, place):
    names = ["Illinois", "Michigan", "Ohio", "Oregon", "Virginia", "Washington", "West Virginia"]
    assert parse(raw, names).jurisdiction == place


def test_filler_is_not_searched_for():
    assert [g.phrases[0] for g in parse("question about breaking a lease please help", []).alternatives[0]] == [("breaking", "a", "lease")]


@pytest.mark.parametrize("raw, first", [
    ("security deposit Texas", "tex. prop. code § 92.103"),
    ("my landlord changed the locks [UT]", "utah code § 78b-6-814"),
    ("eviction California", "cal. civ. proc. code § 1161"),
])
def test_the_main_law_of_the_state_goes_first(raw, first):
    plan = parse(raw, ["California", "Texas", "Utah"])
    assert landmarks(plan.said, plan.jurisdiction)[0] == first


@pytest.mark.parametrize("raw", ["N.C. § 8C-1, Rule 1005", "NC 8C-1 rule 1005"])
def test_a_court_rule_inside_a_section(raw):
    plan = parse(raw, ["North Carolina", "Texas"])
    assert (plan.jurisdiction, plan.section_number) == ("North Carolina", "8c-1, rule 1005")


def test_every_topic_is_known_by_its_name():
    assert IDEAS.keys() == STATE_LAWS.keys()
    missed = [(topic, state) for topic, by_state in STATE_LAWS.items() for state, laws in by_state.items()
              if laws[0] not in laws_for(f" {parse(topic, []).said.strip()} ", state)]
    assert missed == []


@pytest.mark.parametrize("raw, law", [
    ("[Michigan] My boss keeps cutting my hours and now won't give me my last paycheck", "mich. comp. laws § 408.475"),
    ("Georgia: no heat in our apartment for two weeks and the landlord ignores us", "o.c.g.a. § 44-7-13"),
    ("What can I do about my copyright being used in Texas", "17 u.s.c. § 501"),  # only federal law covers it
    ("abortion Texas", "tex. health & safety code § 170a.002"),
    ("gay marriage Texas", "tex. fam. code § 6.204"),
    ("gay marriage", "28 u.s.c. § 1738c"),
    ("trans rights", "42 u.s.c. § 2000e-2"),
    ("do I need an id to vote in Georgia", "o.c.g.a. § 21-2-417"),
    ("can felons vote in Michigan", "mich. comp. laws § 168.758b"),
    ("absentee ballot Georgia", "o.c.g.a. § 21-2-380"),
    ("my dog likes the park in Texas", None),
])
def test_a_story_is_recognised_by_its_ideas(raw, law):
    plan = parse(raw, ["Georgia", "Michigan", "Texas"])
    found = landmarks(plan.said, plan.jurisdiction)
    assert law in found if law else not found


@pytest.mark.parametrize("raw, named", [
    ("Cited for California Penal Code 594.2(A) Possession of Graffiti Tools", ("594.2", ["penal"])),
    ("charged under Florida statute 843.02, what is it", ("843.02", [])),
    ("Florida section 8 landlord won't fix the heat", None),  # a housing programme, not a law
    ("is there a Florida law against 16 year olds driving", None),
])
def test_a_section_named_in_a_story(raw, named):
    assert parse(raw, ["California", "Florida"]).named_section == named


def test_every_suggested_topic_leads_to_its_laws():
    for topic, (_, title, _) in TOPICS.items():
        for place, laws in citations_of(topic).items():
            assert landmarks(parse(title, []).said, place)[0] in [law.lower() for law in laws], (title, place)


@pytest.mark.parametrize("raw, place, citation", [
    ("Okla. Stat. tit. 47, § 11-902", "Oklahoma", "okla. stat. tit. 47, § 11-902"),
    ("Cal. Penal Code § 459(a)", "California", "cal. penal code § 459"),
    ("720 ILCS 5/16-25", "Illinois", "720 ilcs 5/16-25"),
    ("KSA 58-25,108", "Kansas", "k.s.a. 58-25,108"),
])
def test_a_citation_as_we_write_it_is_looked_up_and_nothing_else(raw, place, citation):
    plan = parse(raw, ["California", "Illinois", "Kansas", "Oklahoma"])
    assert (plan.jurisdiction, plan.sure_citation, plan.alternatives) == (place, citation, [])


def test_state_rules_are_not_read_as_a_code():
    assert parse("Cal. Code Regs. tit. 8, § 3203", ["California"]).sure_citation is None
