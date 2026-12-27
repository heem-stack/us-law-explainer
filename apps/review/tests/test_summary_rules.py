"""The checks on a rewrite that need no model. Each law below is real wording, with
a mistake a model made or could make."""
import pytest

from app.services.summary_rules import problems


@pytest.mark.parametrize("law, rewrite, said", [
    ("The deposit shall be returned within 30 days.", "The landlord must return the deposit. It takes 30 days.", "upper limit"),
    ("Notice of at least 30 days is required.", "Notice of 30 days is required.", "lower limit"),
    ("A tenant pays, unless the home is unsafe.", "A tenant pays. The home is unsafe.", "exception"),
    ("Except as otherwise provided, a tenant pays.", "A tenant pays, but not if it rains.", "as otherwise provided"),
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
    # Mistakes in the first fifty drafts.
    ("The cost must not exceed 30 dollars.", "The cost must be less than 30 dollars.", "allows exactly 30"),
    ("A lease of at least two years.", "A lease of more than two years.", "counts exactly 2"),
    ("A lease of less than 60 days.", "A lease of up to 60 days.", 'the law says "less than 60"'),
    ("A person may use force to prevent arson.", "A person can use force to stop someone from starting a fire.", "arson"),
    ("There is an infestation of rodents.", "There are pests.", "rodents"),
    ("In that case section 33-1314 applies.", "In that case a different part of the law applies.", 'section 33-1314'),
    ("Such an agreement is void.", "Such an agreement is a bad idea.", "no legal effect"),
    ("He shall be fined or imprisoned, or both.", "The person pays a fine and goes to prison.", "or both"),
    ("The notice must state the approximate time.", "The notice must say the time.", "approximate"),
    ("If there is visible evidence of mold, the tenant may leave.", "If there is mold, the tenant can leave.", "visible"),
    ("The wages shall continue as a penalty at the same rate until paid.", "The penalty is the same amount as the wages until they are paid.", "at the same rate"),
    ("The employer must pay the wages without abatement or reduction.", "The employer must pay the wages.", "in full"),
    ("The court shall exclude recovery, except to the extent of the net savings.", "The court must not award damages. It must subtract the net savings.", "except to the extent"),
    ("A person threatens another to assist in the interests of a gang or to cause another to join a gang.", "A person threatens another to help someone join a gang.", "in the interests of"),
    ("A person who unlawfully enters the home.", "A person who comes into the home without permission.", "unlawfully"),
])
def test_a_changed_law_is_reported(law, rewrite, said):
    assert any(said in p for p in problems(law, rewrite)), problems(law, rewrite)


@pytest.mark.parametrize("law, rewrite", [
    ("The deposit shall be returned within 30 days.", "The landlord must return the deposit in up to 30 days."),
    ("Unless otherwise provided by law, a tenant pays.", "A tenant pays, unless another law says so."),
    ("Consent shall not be unreasonably withheld.", "The tenant must not unreasonably refuse consent."),
    ("A lack of damage does not preclude conviction.", "A person can still be convicted even if there is no damage."),
    ("A person who violates s. 775.082 pays a fine not exceeding five hundred dollars.",
     "A person who breaks s. 775.082 pays a fine of up to $500."),
    ("The cost must not exceed 30 dollars, and a fee of less than 5 dollars is waived.",
     "The cost is up to 30 dollars. A fee of less than 5 dollars does not have to be paid."),
    ("In that case section 33-1314 applies.", "In that case section 33-1314 applies."),
    ('The sign must say "NO TRESPASSING ON THIS LAND."', "The sign must say “No trespassing on this land.”"),
])
def test_a_faithful_rewrite_passes(law, rewrite):
    assert problems(law, rewrite) == []


def test_a_list_needs_opening_words():
    assert any("no opening words" in p for p in problems("(c) Limit any powers of the department.", "- limit any powers of the department."))
    assert problems("The department may inspect or test.", "The department can do any of these:\n- inspect; or\n- test.") == []


@pytest.mark.parametrize("law, wrong, right", [
    ("The board shall vote upon the adoption of the plan.", "The board must vote to adopt the plan.", "The board must vote on whether to adopt the plan."),
    ("The board may buy land for any of such purposes.", "The board can buy land for any purpose.", "The board can buy land for any of these purposes."),
])
def test_a_rule_is_not_made_wider(law, wrong, right):
    assert problems(law, wrong) and problems(law, right) == []


def test_item_numbers_inside_a_sentence_are_not_amounts():
    assert problems("It is exempt if it is: 1.A boat of the state. 2.A lifeboat.", "It is exempt if it is:\n- a boat of the state; or\n- a lifeboat.") == []
