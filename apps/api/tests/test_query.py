import pytest

from app.services.query import landmarks, parse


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
    ("eviction California", "cal. civ. proc. code § 1161"),  # its own list wins over the shared one
])
def test_the_main_law_of_the_state_goes_first(raw, first):
    plan = parse(raw, ["California", "Texas", "Utah"])
    assert landmarks(plan.said, plan.jurisdiction)[0] == first


@pytest.mark.parametrize("raw", ["N.C. § 8C-1, Rule 1005", "NC 8C-1 rule 1005"])
def test_a_court_rule_inside_a_section(raw):
    plan = parse(raw, ["North Carolina", "Texas"])
    assert (plan.jurisdiction, plan.section_number) == ("North Carolina", "8c-1, rule 1005")
