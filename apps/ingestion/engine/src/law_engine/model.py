"""The one record shape every source produces and the loader consumes."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date


@dataclass(slots=True, frozen=True)
class Level:
    """One step of the hierarchy above a section, e.g. Title 11."""

    kind: str
    num: str = ""
    name: str = ""

    @property
    def label(self) -> str:
        if self.kind in ("code", "law") and self.name:
            return self.name
        if self.num:
            return f"{self.kind.replace('_', ' ').title()} {self.num}"
        return self.name

    @property
    def key(self) -> str:
        return f"{self.kind}={self.num or self.name}"


@dataclass(slots=True)
class LawRecord:
    """One section of law, whole: nested subsections are part of its text.

    A section is the unit people cite and read. Splitting subsections into
    separate rows left sections such as 18 U.S.C. 1001 with no text of their
    own."""

    identifier: str  # stable within the jurisdiction, across releases
    citation: str
    section_number: str | None
    heading: str | None
    text: str
    path: tuple[Level, ...]
    source_url: str | None
    raw_format: str
    effective_date: date | None = None  # only when the source states one
    status: str = "active"
    citations_out: list[str] = field(default_factory=list)
    source_id: str | None = None  # only when it is one of the release's more_sources


@dataclass(slots=True, frozen=True)
class Jurisdiction:
    code: str
    name: str
    level: str  # 'federal' | 'state'


@dataclass(slots=True, frozen=True)
class Source:
    id: str
    name: str
    publisher: str
    is_official: bool
    url: str
    license: str
    attribution: str | None
    retrieved_on: date
    currency_note: str | None


@dataclass(slots=True)
class Release:
    """What a source says it published, to check what we loaded against."""

    source: Source
    jurisdiction: Jurisdiction
    corpus: str  # 'constitution' | 'statutes' | 'regulations'
    scope: str  # prefix shared by every identifier in this release
    expected_sections: int | None
    # How one of its titles is cited, e.g. "{} U.S.C.", where "Title 18" alone
    # could be another body's.
    title_form: str = "Title {}"
    more_sources: tuple[Source, ...] = ()  # others that some of its records come from


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


_WS = re.compile(r"[ \t\u00a0]+")


def squash(text: str) -> str:
    """Collapse runs of spaces inside lines and drop blank lines."""
    lines = (_WS.sub(" ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)
