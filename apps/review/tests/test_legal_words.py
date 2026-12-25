"""The hand-written word lists."""
import re

import pytest

from app.services import legal_words
from app.services.legal_words import everyday_wording, legalese, terms_to_keep, words_to_know


def test_every_pattern_is_valid_and_every_entry_has_a_meaning():
    for pattern, phrase in legal_words.EVERYDAY:
        assert re.compile(pattern) and phrase.strip()
    terms = [term for term, _, _ in legal_words.DEFINED]
    assert len(terms) == len(set(terms))
    for term, pattern, meaning in legal_words.DEFINED:
        assert re.compile(pattern) and term and meaning.strip()


def test_the_longer_phrase_wins():
    assert everyday_wording("a decree of dissolution of marriage") == [
        ("dissolution of marriage", "divorce"), ("decree", "final court order")]


def test_terms_without_an_exact_everyday_phrase_are_kept_and_explained():
    assert terms_to_keep("An affidavit of the creditor") == ["creditor", "affidavit"]
    assert words_to_know("The creditor signs it.") == [("creditor", "someone who is owed money")]
    assert words_to_know("The tenant signs it.") == []


@pytest.mark.parametrize("text, found", [
    ("Notwithstanding that, such person pays.", ["notwithstanding", "such person"]),
    ("A pet such as a dog.", []),
])
def test_legalese_left_in_a_rewrite(text, found):
    assert legalese(text) == found
