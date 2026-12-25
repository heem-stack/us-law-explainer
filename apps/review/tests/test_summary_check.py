import pytest

from app.models import PlainLanguageSummary
from app.services.summary_check import compare, numbers


@pytest.mark.parametrize("text, found", [
    ("not more than $1,000 or twenty-one years", {1000, 21}),
    ("five hundred dollars and one hundred and eighty days", {500, 180}),
    ("a fine of $2.5 million and 0.08 percent", {2_500_000, 0.08}),
    ("under section 12(b)(3) or 18 U.S.C. § 1001, (4) no one", set()),
    ("sections 5, 6 and 7 of chapter 40", set()),
])
def test_numbers_are_read_in_digits_and_words(text, found):
    assert numbers(text) == found


def test_compare_names_what_was_added_and_what_was_left_out():
    law = "fined not more than five thousand dollars or imprisoned not more than 90 days"
    assert compare("You can be fined up to $5,000 or jailed for up to 90 days.", law) == ([], [])
    assert compare("You can be fined up to $500.", law) == (["500"], ["90", "5,000"])


def test_the_review_page_points_at_a_number_the_law_does_not_have(client, db_session, add_law):
    law = add_law()
    summary = PlainLanguageSummary(statute_version_id=law.id, summary_text="You can be jailed for 45 days.", model_used="m")
    db_session.add(summary)
    db_session.commit()
    page = client.get(f"/review/plain-language/{summary.id}").text
    assert "Check these numbers:</strong> 45." in page
    assert "Before you approve, compare these with the law" in page
