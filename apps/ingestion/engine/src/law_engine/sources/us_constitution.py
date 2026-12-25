"""The Constitution of the United States, from the edition Congress printed
(House Document 110-50, Government Publishing Office), which includes all 27
amendments. Its editor's footnotes and ratification histories are left out."""

from __future__ import annotations

import html
import re
from collections.abc import Iterator
from datetime import date
from pathlib import Path

from law_engine.fetch import fetch
from law_engine.model import Jurisdiction, LawRecord, Level, Release, Source

PAGE = "https://www.govinfo.gov/content/pkg/CDOC-110hdoc50/html/CDOC-110hdoc50.htm"
_ORDINALS = (
    "First Second Third Fourth Fifth Sixth Seventh Eighth Ninth Tenth Eleventh Twelfth Thirteenth Fourteenth "
    "Fifteenth Sixteenth Seventeenth Eighteenth Nineteenth Twentieth Twenty-First Twenty-Second Twenty-Third "
    "Twenty-Fourth Twenty-Fifth Twenty-Sixth Twenty-Seventh"
).split()
_ARTICLE = re.compile(r"^ {20,}Article \[?([IVX]+)\.\]?(?:\\\d+\\)?\s*$")
_SECTION = re.compile(r"^ {4}Section (\d+)\. ")
EXPECTED = 1 + 21 + 3 + 27  # preamble, sections of Articles I-IV, Articles V-VII, amendments


def _paragraphs(lines: list[str]) -> str:
    out: list[str] = []
    for line in lines:
        text = line.strip()
        if not text:
            continue
        if line.startswith("    ") and not line.startswith("     ") or not out:
            out.append(text)
        else:
            out[-1] += ("" if out[-1].endswith("-") else " ") + text
    # \\1\\ marks clause numbers and footnotes the editors added.
    return "\n".join(re.sub(r"\\\d+\\", "", p).strip() for p in out)


def parse(page: str) -> Iterator[tuple[str, str, str]]:
    """Yields (article or amendment, section or '', text)."""
    text = html.unescape(re.sub(r"<[^>]+>", "", page)).replace("\r", "")
    text = text[text.index("\nWe the People of the United States") + 1 : text.index("PROPOSED AMENDMENTS TO THE CONSTITUTION NOT RATIFIED")]
    # Footnotes sit between two rules.
    body = "".join(text.split("-" * 75)[::2])
    original, amendments = body.split("ARTICLES IN ADDITION TO, AND AMENDMENT OF,", 1)
    yield from _split(original.split("\ndone in Convention")[0], "article")
    yield from _split(re.sub(r"\n +Proposal and Ratification\s*\n.*?(?=\n {20,}Article |\Z)", "\n", amendments, flags=re.S), "amendment")


def _split(text: str, kind: str) -> Iterator[tuple[str, str, str]]:
    unit, section, lines = ("preamble" if kind == "article" else ""), "", []
    for line in [*text.split("\n"), None]:
        article = line is not None and _ARTICLE.match(line)
        new_section = line is not None and kind == "article" and _SECTION.match(line)
        if line is None or article or new_section:
            if unit and (done := _paragraphs(lines)):
                yield (unit if unit == "preamble" else f"{kind} {unit}"), section, done
            lines = []
            if article:
                unit, section = article[1], ""
                continue
            if new_section:
                section = new_section[1]
        if line is not None:
            lines.append(line)


class USConstitution:
    def __init__(self, root: Path) -> None:
        self.page = fetch(PAGE, root / "constitution.htm")
        self.release = Release(
            source=Source(
                id="us-constitution-hdoc-110-50", name="The Constitution of the United States of America, As Amended",
                publisher="U.S. Government Publishing Office (House Document 110-50)", is_official=True, url=PAGE,
                license="Public domain (U.S. government work)", attribution=None, retrieved_on=date.fromtimestamp(self.page.stat().st_mtime),
                currency_note="Includes all 27 amendments. The Constitution has not been amended since 1992.",
            ),
            jurisdiction=Jurisdiction("US", "United States", "federal"),
            corpus="constitution", scope="const:", expected_sections=EXPECTED,
        )

    def records(self) -> Iterator[LawRecord]:
        top = Level("constitution", "", "Constitution of the United States")
        for unit, section, text in parse(self.page.read_text("latin-1")):
            kind, _, roman = unit.partition(" ")
            if kind == "preamble":
                citation, number, heading, path = "U.S. Const. pmbl.", "", "Preamble", (top,)
            elif kind == "amendment":
                name = _ORDINALS[_roman(roman) - 1]
                citation, number, heading = f"U.S. Const. amend. {roman}", roman, f"{name} Amendment"
                path = (top, Level("amendments", "", "Amendments to the Constitution"))
            else:
                citation = f"U.S. Const. art. {roman}" + (f", § {section}" if section else "")
                number = section or roman
                heading = f"Article {roman}" + (f", Section {section}" if section else "")
                path = (top, Level("article", roman, "")) if section else (top,)
            yield LawRecord(
                identifier=f"const:{unit.replace(' ', '-')}" + (f"/{section}" if section else ""), citation=citation,
                section_number=number or None, heading=heading, text=text, path=path, source_url=PAGE, raw_format="gpo_text",
            )


def _roman(numeral: str) -> int:
    values = [{"I": 1, "V": 5, "X": 10}[c] for c in numeral]
    return sum(-v if any(v < later for later in values[i + 1 : i + 2]) else v for i, v in enumerate(values))
