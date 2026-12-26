"""Finds the day a law's own words say it starts or stops applying.

States print the words in force now and the words that replace them later as two
sections with one number, and our source gives both the same date. The words
themselves say which is which: "This section shall become operative on January 1,
2027." They are read each time a law is shown, so on that day the answer changes
by itself. Only a plain statement about the whole section counts. One that hangs
on a condition, or is about one part, is left alone."""

import re
from datetime import date
from typing import NamedTuple

_MONTHS = "january february march april may june july august september october november december".split()
_DAY = r"(?P<{0}>(?:Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sept?|Oct|Nov|Dec)[a-z]*\.?\s+\d{{1,2}},\s+\d{{4}})"

# Printed above or beside the section by the state: "Definitions [Effective until Jan. 1, 2027]",
# "Section effective July 1, 2027. See, also, ...", "EFFECTIVE JUNE 30, 2029 PER CHAPTER 514 OF 2023".
_LABEL = re.compile(
    rf"(?:^|\[|\()\s*(?:(?:this\s+)?section\s+)?effective\s+(?:(?:until|through)\s+{_DAY.format('ends')}|(?:on\s+)?{_DAY.format('starts')})"
    r"(?=\s*(?:[\].);]|$|per\s+chapter|see\b))", re.I)
_THIS = r"(?:^|[.;)\]]\s+|\n\s*)(?:\([\w.]{1,4}\)\s*)*this\s+section\s+"
_STARTS = re.compile(
    rf"{_THIS}(?:(?:shall|will)\s+)?(?:be|become|becomes|is|take|takes)\s+(?:operative|effective|effect)\s+(?:only\s+)?(?:on|beginning)\s+{_DAY.format('starts')}\s*\.", re.I)
_ENDS = re.compile(
    rf"{_THIS}(?:(?:shall|will)\s+)?(?:remains?\s+(?:in\s+effect|operative)\s+(?:only\s+)?until|(?:is|be)\s+repealed\s+(?:on|effective)|expires?\s+(?:on\s+)?)\s*"
    rf"{_DAY.format('ends')}(?=\s*(?:\.|,?\s+(?:and|unless)\b))", re.I)


# Such words stand at the top of a section or at its end, so a search page need not read the middle of every law.
TOP, TAIL = 300, 4000


class Stated(NamedTuple):
    starts: date | None = None
    ends: date | None = None

    @property
    def in_force(self) -> bool:
        today = date.today()
        return not (self.starts and self.starts > today or self.ends and self.ends <= today)


def _day(words: str) -> date | None:
    month, day, year = re.match(r"([A-Za-z]+)\.?\s+(\d+),\s+(\d+)", words).groups()
    number = next(i for i, name in enumerate(_MONTHS, 1) if name.startswith(month.lower()[:3]))
    try:
        return date(int(year), number, int(day))
    except ValueError:
        return None


def stated_dates(heading: str | None, text: str) -> Stated:
    if len(text) > TOP + TAIL:
        text = f"{text[:TOP]}\n{text[-TAIL:]}"
    label = _LABEL.search(heading or "") or _LABEL.match(text)
    if label:
        return Stated(*(label[k] and _day(label[k]) for k in ("starts", "ends")))
    # The rule about the section itself comes last. The last one said wins.
    starts, ends = (list(rule.finditer(text)) for rule in (_STARTS, _ENDS))
    return Stated(starts and _day(starts[-1]["starts"]) or None, ends and _day(ends[-1]["ends"]) or None)
