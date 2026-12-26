"""Mends typing slips: "security deposti" finds nothing without this.

A word is mended only if the meaning model has never seen it and no law uses it
(almost none, when it is one slip from a word in our own lists), so an old legal
word is left alone. The reader is told what was
searched instead (`searched_for` in the answer)."""

import re
import string
from functools import lru_cache

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services import meaning
from app.services.query import LANDMARKS, PLAIN_TO_LEGAL

SHORTEST = 5
# With two million sections, a common slip is in a few of them too.
FEW_LAWS = 20
# Slips the rules below get wrong: "sherrif" is nearer to "Sherri".
_OFTEN = {"sherrif": "sheriff", "lisence": "license", "liscense": "license"}
_TYPED = re.compile(r"(?<![\w.'’-])[A-Za-z]+(?![\w'’-])")


@lru_cache(maxsize=1)
def _known() -> frozenset[str]:
    phrases = [*PLAIN_TO_LEGAL, *LANDMARKS, *(p for ps in PLAIN_TO_LEGAL.values() for p in ps)]
    return frozenset(word for phrase in phrases for word in re.findall("[a-z]+", phrase))


def _one_slip_away(word: str) -> set[str]:
    cuts = [(word[:i], word[i:]) for i in range(len(word) + 1)]
    letters = string.ascii_lowercase
    return (
        {a + b[1:] for a, b in cuts if b}
        | {a + b[1] + b[0] + b[2:] for a, b in cuts if len(b) > 1}
        | {a + c + b[1:] for a, b in cuts if b for c in letters}
        | {a + c + b for a, b in cuts for c in letters}
    )


def _mend(word: str, laws: int) -> str | None:
    if word in _OFTEN:
        return _OFTEN[word]
    near = _one_slip_away(word)
    if laws < FEW_LAWS and (ours := sorted(near & _known())):
        return ours[0]
    # Outside our own words the guess is weaker, so any use at all saves the word.
    return meaning.most_common(sorted(near)) if laws == 0 else None


def mend(db: Session, raw: str) -> str:
    """`raw` with its slips mended, or unchanged."""
    if '"' in raw:
        return raw  # they asked for exact words
    typed = {w for w in _TYPED.findall(raw) if len(w) >= SHORTEST}
    strange = [w for w in typed if w.lower() not in _known() and not meaning.real_words([w.lower()])]
    fixes = {}
    for word in strange[:5]:
        if better := _mend(word.lower(), _laws_using(db, word.lower())):
            fixes[word] = better
    return _TYPED.sub(lambda m: fixes.get(m[0], m[0]), raw)


def _laws_using(db: Session, word: str) -> int:
    # Without MATERIALIZED, Postgres reads the whole table to count a word that
    # is in no law: it guesses that thousands have it.
    return db.execute(
        text("""WITH used AS MATERIALIZED (
                  SELECT 1 FROM law_search WHERE tsv @@ plainto_tsquery('english', :word))
                SELECT count(*) FROM used"""),
        {"word": word},
    ).scalar_one()
