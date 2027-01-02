from app.services.flesch_kincaid import (
    count_syllables,
    flesch_kincaid_grade,
    in_target_band,
    split_sentences,
    split_words,
)


def test_split_sentences_basic():
    # The grade formula only needs a sentence *count*; terminal punctuation is
    # consumed by the splitter and is not expected back in each piece.
    assert split_sentences("Hi there. How are you? Fine!") == ["Hi there", "How are you", "Fine"]


def test_split_sentences_empty():
    assert split_sentences("") == []
    assert split_sentences("   ") == []


def test_split_words_strips_punctuation():
    assert split_words("It's a statute, not a guess.") == ["It's", "a", "statute", "not", "a", "guess"]


def test_count_syllables_minimum_one():
    assert count_syllables("") == 0
    assert count_syllables("a") == 1
    assert count_syllables("strengths") >= 1


def test_count_syllables_silent_e():
    assert count_syllables("code") == 1
    assert count_syllables("statute") == 2


def test_grade_empty_text_is_zero():
    assert flesch_kincaid_grade("") == 0.0
    assert flesch_kincaid_grade("   ") == 0.0


def test_grade_simple_sentence_is_low():
    # Short words, short sentence -> low grade level.
    grade = flesch_kincaid_grade("The cat sat on the mat.")
    assert grade < 4.0


def test_grade_complex_sentence_is_high():
    complex_text = (
        "Notwithstanding any provision of this subchapter to the contrary, "
        "the aforementioned jurisdictional prerequisites shall be deemed "
        "satisfied upon promulgation of the implementing regulations."
    )
    grade = flesch_kincaid_grade(complex_text)
    assert grade > 10.0


def test_in_target_band():
    assert in_target_band(4.0) is True
    assert in_target_band(6.0) is True
    assert in_target_band(5.0) is True
    assert in_target_band(3.9) is False
    assert in_target_band(6.1) is False


def test_each_item_of_a_list_counts_as_a_sentence():
    items = ["The tenant must pay rent", "The tenant must keep the home clean", "The tenant must not break things"]
    assert flesch_kincaid_grade("- " + ";\n- ".join(items)) == flesch_kincaid_grade(". ".join(items))
