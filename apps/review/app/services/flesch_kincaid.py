"""Flesch-Kincaid Grade Level scoring, implemented from the published formula
rather than assuming a third-party library -- per the review-workstream brief.

    FKGL = 0.39 * (total_words / total_sentences) + 11.8 * (total_syllables / total_words) - 15.59

Syllable counting is the one genuinely fuzzy part of this formula in any
implementation (this one included): it uses a standard vowel-group heuristic
with the common English adjustments (silent trailing "e", "le" endings that
add a syllable, minimum of one syllable per word). It will be slightly wrong
on edge cases (abbreviations, numerals, unusual proper nouns) -- that is
expected and is exactly why the score *gates the human review queue rather
than substituting for it* (mvp-tech-spec.md §6.1 step 2).
"""
import re

# A line break ends a sentence too, so each item of a list counts as one.
_SENTENCE_END_RE = re.compile(r"[.!?]+(?:\s|$)|\n+")
_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
_VOWEL_GROUP_RE = re.compile(r"[aeiouy]+")


def count_syllables(word: str) -> int:
    """Estimate syllables in a single word using a vowel-group heuristic."""
    word = word.lower().strip()
    if not word:
        return 0

    groups = _VOWEL_GROUP_RE.findall(word)
    count = len(groups)

    # Silent trailing "e" (e.g. "statute", "code") does not usually add a syllable,
    # unless the word ends in "le" preceded by a consonant (e.g. "title", "simple").
    if word.endswith("e") and not word.endswith("le"):
        count -= 1

    return max(count, 1)


def split_words(text: str) -> list[str]:
    return _WORD_RE.findall(text)


def split_sentences(text: str) -> list[str]:
    text = text.strip()
    if not text:
        return []
    parts = _SENTENCE_END_RE.split(text)
    return [p for p in (s.strip() for s in parts) if p]


def flesch_kincaid_grade(text: str) -> float:
    """Return the Flesch-Kincaid Grade Level for `text`.

    Returns 0.0 for empty or whitespace-only input rather than raising, since
    callers (the review queue) need to score drafts that may legitimately be
    blank while an editor is still writing them.
    """
    words = split_words(text)
    sentences = split_sentences(text)

    if not words or not sentences:
        return 0.0

    total_words = len(words)
    total_sentences = len(sentences)
    total_syllables = sum(count_syllables(w) for w in words)

    grade = (
        0.39 * (total_words / total_sentences)
        + 11.8 * (total_syllables / total_words)
        - 15.59
    )
    return round(grade, 1)


TARGET_GRADE_MIN = 4.0
TARGET_GRADE_MAX = 6.0


def in_target_band(grade: float) -> bool:
    """Whether a score falls in the EPA-recommended 4th-6th grade band
    (mvp-tech-spec.md §1.1, §1.3). Outside the band flags the draft for
    rewrite -- it never auto-rejects or auto-approves (§6.1 step 2)."""
    return TARGET_GRADE_MIN <= grade <= TARGET_GRADE_MAX
