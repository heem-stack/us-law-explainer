"""Search by meaning: finds "Unlawful detainer" for "can they throw me out".

A small free model (`app/meaning_model`) turns a text into 512 numbers: the
average of a stored row for each word piece. That takes well under a
millisecond and needs no graphics card or outside service.

`law_meaning` keeps only the sign of each number, 64 bytes a section. A search
counts differing signs over one place's sections, then works out the full
numbers for the closest hundred from their text. On the test questions this
ranks as well as storing all the numbers, in an eighth of the space of bytes.

`scripts/build_meaning.py` fills the table, and must use the same `law_text`.
"""

import uuid
from functools import lru_cache
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

MODEL = Path(__file__).resolve().parents[1] / "meaning_model"
DIMENSIONS = 512
MAX_PIECES = 512
# How much of a section's text counts, after its heading and chapter names.
TEXT_CHARS = 1200
NEAREST = 100
# A long law can stray from its subject; its heading and chapter don't.
TITLE_WEIGHT = 0.35


@lru_cache(maxsize=1)
def _model() -> tuple[Tokenizer, np.ndarray, np.ndarray]:
    tokenizer = Tokenizer.from_file(str(MODEL / "tokenizer.json"))
    # Read from disk as needed, so the API's memory holds only the rows in use.
    return tokenizer, np.load(MODEL / "vectors.npy", mmap_mode="r"), np.load(MODEL / "scales.npy")


def embed(texts: list[str]) -> np.ndarray:
    """One row of length 1 for each text; zeros for a text with no words."""
    tokenizer, vectors, scales = _model()
    rows = np.zeros((len(texts), DIMENSIONS), np.float32)
    for row, encoding in zip(rows, tokenizer.encode_batch(texts, add_special_tokens=False)):
        if pieces := encoding.ids[:MAX_PIECES]:
            row[:] = scales[pieces] @ vectors[pieces].astype(np.float32)
    return rows / np.maximum(np.linalg.norm(rows, axis=1, keepdims=True), 1e-9)


def real_words(phrase: list[str]) -> set[str]:
    """Those the model knows whole. "zzzqqq" is only known in pieces."""
    tokenizer, _, _ = _model()
    return {word for word in phrase if tokenizer.token_to_id(word) is not None}


def most_common(words: list[str]) -> str | None:
    """The most used of `words`; None when the model knows none of them."""
    tokenizer, _, _ = _model()
    known = [(number, word) for word in words if (number := tokenizer.token_to_id(word)) is not None]
    return min(known)[1] if known else None


def signs(vector: np.ndarray) -> str:
    """The sign of each number, as PostgreSQL reads a bit string."""
    return "x" + np.packbits(vector > 0).tobytes().hex()


def law_text(heading: str | None, breadcrumb: str | None, body: str) -> str:
    chapters = [part.split(": ", 1)[-1] for part in (breadcrumb or "").split(" › ")][-2:]
    return f"{heading or ''} {' - '.join(chapters)}. {body[:TEXT_CHARS]}"


def question_vector(question: str, bare: str, legal: list[str]) -> np.ndarray:
    """What they typed, the same without its filler, and the law's words for
    it. The law's words count as much as theirs."""
    typed, plain, law = embed([question, bare, " ".join(legal)])
    return _unit(_unit(typed + law) + _unit(plain + law))


def _unit(vector: np.ndarray) -> np.ndarray:
    return vector / max(float(np.linalg.norm(vector)), 1e-9)


# The closest by sign alone, with the words `closest_first` reads.
NEAREST_SQL = f"""
    WITH near AS MATERIALIZED (
      SELECT statute_version_id FROM law_meaning
      WHERE jurisdiction_id = ANY(CASE WHEN CAST(:place AS uuid) IS NOT NULL THEN ARRAY[CAST(:place AS uuid)]
                                  ELSE ARRAY(SELECT id FROM jurisdiction WHERE level = 'federal') END)
      ORDER BY bit_count(signs # CAST(:signs AS bit(512))), statute_version_id LIMIT {NEAREST})
    SELECT ls.statute_version_id, ls.jurisdiction_id, ARRAY[cn.heading, cn.breadcrumb, left(sv.raw_text, {TEXT_CHARS})]
    FROM near JOIN law_search ls USING (statute_version_id)
    JOIN code_node cn ON cn.id = ls.code_node_id
    JOIN statute_version sv ON sv.id = ls.statute_version_id"""


def closest_first(vector: np.ndarray, found: list[tuple[uuid.UUID, list[str | None]]]) -> list[uuid.UUID]:
    """Puts what NEAREST_SQL found in order, by the full numbers of its words."""
    if not found:
        return []
    whole = embed([law_text(heading, breadcrumb, body or "") for _, (heading, breadcrumb, body) in found]) @ vector
    titles = [f"{heading or ''} {(breadcrumb or '').split(' › ')[-1].split(': ', 1)[-1]}" for _, (heading, breadcrumb, _) in found]
    closeness = (1 - TITLE_WEIGHT) * whole + TITLE_WEIGHT * (embed(titles) @ vector)
    return [found[i][0] for i in np.argsort(-closeness, kind="stable")]
