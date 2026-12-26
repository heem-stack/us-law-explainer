"""The checks on a rewrite that need no model. Each law below is real wording, with
a mistake a model made or could make."""
import pytest

from app.services.summary_rules import problems


@pytest.mark.parametrize("law, rewrite, said", [
    ("The deposit shall be returned within 30 days.", "The landlord must return the deposit. It takes 30 days.", "upper limit"),
    ("Notice of at least 30 days is required.", "Notice of 30 days is required.", "lower limit"),
    ("A tenant pays, unless the home is unsafe.", "A tenant pays. The home is unsafe.", "exception"),
    ("A landlord shall not enter.", "A landlord can enter.", 'no "not"'),
    ("A person who knowingly sells it is guilty.", "A person who sells it is guilty.", "requires knowing"),
    ("A person who willfully does so pays.", "A person who does so pays.", "willfully"),
    ("It is presumed that the tenant left.", "The tenant left.", "presumes"),
    ("A landlord shall give written notice.", "A landlord must give notice.", "written"),
    ("The fine is $500.", "The fine is $5,000.", "numbers that are not in the law: 5,000"),
    ("The fine is $500.", "There is a fine.", "numbers left out: 500"),
    ("A landlord shall give notice.", "A landlord should give notice.", "should"),
    ("A person is guilty of theft.", "A person is guilty of theft and can go to jail.", "jail or prison is not in the law"),
    ('The sign must say "NO TRESPASSING ON THIS LAND".', "The sign must say to stay out.", "quotation marks"),
    ("A pole shall be marked ''Dangerous. Keep Away''.", 'A pole must be marked "Dangerous."', "quotation marks"),
    ("The board may:\n(1) hire staff;\n(2) rent space.", "The board may do all of these:\n- hire staff\n- rent space", "all"),
    ("A tenant pays rent.", "A tenant pays rent. The rest is not provided here.", "stray remark"),
])
def test_a_changed_law_is_reported(law, rewrite, said):
    assert any(said in p for p in problems(law, rewrite)), problems(law, rewrite)


@pytest.mark.parametrize("law, rewrite", [
    ("The deposit shall be returned within 30 days.", "The landlord must return the deposit in up to 30 days."),
    ("Consent shall not be unreasonably withheld.", "The tenant must not unreasonably refuse consent."),
    ("A lack of damage does not preclude conviction.", "A person can still be convicted even if there is no damage."),
    ("A person who violates s. 775.082 pays a fine not exceeding five hundred dollars.",
     "A person who breaks s. 775.082 pays a fine of up to $500."),
    ('The sign must say "NO TRESPASSING ON THIS LAND."', "The sign must say “No trespassing on this land.”"),
])
def test_a_faithful_rewrite_passes(law, rewrite):
    assert problems(law, rewrite) == []
