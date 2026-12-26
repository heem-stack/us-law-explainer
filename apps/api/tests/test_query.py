import pytest

from app.services.query import parse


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
