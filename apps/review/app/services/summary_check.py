"""Compares the numbers in a summary with the numbers in its law.

A wrong amount, age, deadline or prison term is the mistake that does the most
harm and is the easiest to read past, so the review page lists every number that
is in one text and not in the other. It uses no model, and it only points: the
editor decides."""

import re

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
         "eighteen nineteen").split()
_TENS = {w: n * 10 for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
_VALUE = {**{w: n for n, w in enumerate(_ONES)}, **_TENS}
_SCALE = {"hundred": 100, "thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000}
_WORD = "|".join(sorted((*_VALUE, *_SCALE), key=len, reverse=True))
_SPELLED = re.compile(rf"\b(?:{_WORD})(?:(?:[\s-]+(?:and\s+)?)(?:{_WORD}))*\b", re.I)
_DIGITS = re.compile(r"(?<![\w.])\$?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?:\s+(hundred|thousand|million|billion)\b)?(?![\w]*[-.]?\d)", re.I)
# A law's own outline and its pointers to other laws are not amounts.
_CITATIONS = re.compile(r"\b\d+\s+(?:u\.s\.c\.|c\.f\.r\.|stat\.)\s*(?:§+\s*)?[\w.()-]*|\[[^\]]*\]", re.I)
_REFERENCES = re.compile(
    r"(?:§+|\b(?:sections?|subsections?|paragraphs?|chapters?|titles?|articles?|parts?|sec\.|p\.l\.|pub\. l\.|no\.))\s*[\w.():-]+"
    r"(?:\s*(?:,|and|or|to|through)\s*(?=[(\d])[\w.():-]+)*|\(\d+\)",
    re.I)


def _spelled(text: str) -> float:
    total = current = 0
    for word in re.findall(_WORD, text.lower()):
        if word in _SCALE and word != "hundred":
            total, current = total + max(current, 1) * _SCALE[word], 0
        elif word == "hundred":
            current = max(current, 1) * 100
        else:
            current += _VALUE[word]
    return total + current


def numbers(text: str) -> set[float]:
    text = _REFERENCES.sub(" ", _CITATIONS.sub(" ", text))
    found = {float(m[1].replace(",", "") + (m[2] or "")) * _SCALE.get((m[3] or "").lower(), 1) for m in _DIGITS.finditer(text)}
    # "one" is too often "no one" or "one of".
    return found | {float(_spelled(m[0])) for m in _SPELLED.finditer(_DIGITS.sub(" ", text)) if m[0].lower() != "one"}


def _show(values: set[float]) -> list[str]:
    return [f"{v:,.10g}" if v != int(v) else f"{int(v):,}" for v in sorted(values)]


def compare(summary: str, law: str) -> tuple[list[str], list[str]]:
    """(numbers only in the summary, numbers only in the law)"""
    ours, theirs = numbers(summary), numbers(law)
    return _show(ours - theirs), _show(theirs - ours)
