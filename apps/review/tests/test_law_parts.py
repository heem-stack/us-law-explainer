"""Splitting a law into the parts that are rewritten one at a time."""
from app.services.law_parts import label, split


def test_each_top_level_subsection_is_a_part():
    text = "(a) A tenant may leave.\n(b) A landlord must:\n(1) give notice; and\n(2) return the deposit.\n(c) This section applies to homes."
    assert split(text) == [
        "(a) A tenant may leave.",
        "(b) A landlord must:\n(1) give notice; and\n(2) return the deposit.",
        "(c) This section applies to homes.",
    ]


def test_a_rule_is_never_cut_from_the_conditions_joined_by_and():
    items = [f"({n}) the person reasonably believes thing number {n} " + "is so " * 60 + ("; and" if n < 4 else ".") for n in range(1, 5)]
    text = "A person is justified in using force if:\n" + "\n".join(items)
    assert len(text) > 1400
    assert split(text) == [text]


def test_a_long_either_or_list_repeats_its_opening_words():
    items = [f"({n}) the vehicle " + "is parked badly " * 20 + ("; or" if n == 8 else "." if n == 9 else ";") for n in range(1, 10)]
    parts = split("(a) An officer may tow a vehicle if:\n" + "\n".join(items) + "\n(b) The owner pays.")
    assert len(parts) > 2
    assert all(p.startswith("(a) An officer may tow a vehicle if:\n(") for p in parts[:-1])
    assert [i for p in parts[:-1] for i in p.split("\n")[1:]] == items


def test_a_long_paragraph_is_cut_only_between_sentences():
    sentence = "The agency under s. 12 of U.S. Code shall publish the list each year for the public. "
    parts = split(sentence * 20)
    assert len(parts) > 1 and all(p.endswith("public.") for p in parts)
    assert " ".join(parts) == (sentence * 20).strip()


def test_the_words_of_a_sign_are_never_cut():
    before = "Every pole that carries electricity must be kept in good repair at all times. " * 8
    text = before + "A pole shall be marked ''Dangerous. Keep Away''; provided, that a wooden pole is exempt. " + before
    parts = split(text)
    assert len(parts) > 1
    assert sum('marked "Dangerous. Keep Away"; provided' in p for p in parts) == 1


def test_headings_and_publishers_notes_are_left_out():
    text = "90.1 Late fees\nA landlord may charge a late fee. [2016 c.53 §3]\nNote: 90.1 was added to chapter 90."
    assert split(text, "Late fees") == ["A landlord may charge a late fee."]


def test_empty_text_has_no_parts():
    assert split("") == split(" \n ") == []


def test_label():
    assert label("(a) A tenant") == "(a)"
    assert label("(a)(1) A tenant") == "(a)(1)"
    assert label("2. A tenant") == "2."
    assert label("A tenant") == label("A person (b) may") == ""


def test_items_with_their_own_full_stops_stay_under_their_opening_line():
    law = "Nothing in this article shall:\n(a) Stop other agencies.\n(b) Limit the powers of the department."
    assert split(law) == [law]


def test_a_history_note_that_runs_over_two_lines_is_left_out():
    assert split("A person is guilty.\n\n     [18-1405, added 1972, ch. 336; am. 1992, sec.\n3, p. 532.]") == ["A person is guilty."]


def test_a_line_broken_before_a_section_number_stays_one_sentence():
    law = (
        "Residents may fish on the free day.  They may do so without a stamp under W.S.\n"
        "23-2-306, exercise the privileges of licensees subject to limits imposed by\nlaw."
    )
    assert len(split(law)) == 1
    assert "W.S. 23-2-306, exercise" in split(law)[0]
