"""What the readers of state regulations share: the record they produce, the
"shelf" they fetch from and report to, and the ways a web page, a printed page
or a Word file comes down to paragraphs."""

from __future__ import annotations

import re
import subprocess
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from itertools import zip_longest
from pathlib import Path

import httpx
from lxml import etree, html

from law_engine.model import Level
from law_engine.sources.constitution_text import html_lines, mark_struck_out

_WS = re.compile(r"[\s\u00a0\u2002-\u200b\ufeff]+")
_MARK = re.compile(r"(?:\(?(?:\d{1,3}|[A-Za-z]{1,2}|[ivxlIVXL]{1,6})[.)]|\((?:\d{1,3}|[A-Za-z]{1,5})\))$")
# What stands where a rule used to be, or is yet to be.
GONE = re.compile(
    r"\W*(?:(?:rules? .{0,40}|(?:and|to|through)\W+[\d.]+[\w.-]*)\W*)?(repealed|reserved|removed|deleted|expired|transferred|superseded|rescinded|renumb\w*d|redesignated|recodified|recompiled|number not yet utilized|"
    r"suspended|vacated|obsolete|omitted|unassigned|withdrawn|replaced in revision)"
    # "Reserved" and "Repealed by ...", but not "Reserved parking" or "Expired licenses".
    r"(?=\W*$|[.,;:\])\[(—–-]|\s+(?:by|to|at|in|on|as|see|eff\.?|effective|from|under|for (?:future|expansion)|pursuant|IAB|ARC|and (?:repealed|reserved|renumbered)|\d|\W))", re.I)


@dataclass(slots=True)
class Rule:
    number: str
    heading: str
    text: str
    path: tuple[Level, ...]
    url: str


@dataclass
class Shelf:
    """What a reader is given: the way to fetch a page, and where to report."""

    fetch: Callable[..., Path]  # of an address and, where a site wants one, a JSON body
    listed: set[str] = field(default_factory=set)  # numbers the state's own lists name as in force
    gone: set[str] = field(default_factory=set)  # numbers that stand for no text: repealed, reserved
    unread: list[str] = field(default_factory=list)  # pages the site lists but does not serve

    def get(self, url: str, *body: object) -> Path | None:
        try:
            return self.fetch(url, *body)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in (404, 410, 500):  # 500 after several tries: the site can't serve this page
                raise
            self.unread.append(url)
            return None


@dataclass(slots=True)
class Section:
    """One line of a state's list of its sections."""

    number: str
    name: str
    url: str
    path: tuple[Level, ...]  # used only where we hold no neighbour to copy it from
    text: str | None = None  # known already where one page holds a whole chapter
    void: bool = False  # the section's own page says that it is no law
    identifier: str = ""  # where a number alone is not enough to name the section
    citation: str = ""


def flat(text: str) -> str:
    return _WS.sub(" ", text).strip()


def tree(path: Path, encoding: str = "utf-8") -> html.HtmlElement:
    return mark_struck_out(html.fromstring(re.sub(r"^\s*<\?xml[^>]*>", "", path.read_text(encoding, "replace").lstrip("\ufeff"))))


def lines_of(el: html.HtmlElement) -> list[str]:
    return join_marks(html_lines(html.tostring(el, encoding="utf-8"), "/*"))


def join_marks(lines: list[str]) -> list[str]:
    """Puts "(a)" or "A.", alone on its line, before the words it numbers."""
    out: list[str] = []
    for line in lines:
        if out and all(_MARK.match(word) for word in out[-1].split()):
            out[-1] += " " + line
        else:
            out.append(line)
    return out


def layout(path: Path) -> str:
    """A PDF's text with its indents, without page numbers and page breaks."""
    text = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"], capture_output=True, check=True).stdout.decode("utf-8")
    return re.sub(r"\n*(?:\n[ \t]*\d{1,4}[ \t]*)?\n*\f", "\n\f", text)


def numbered(page: str, start: re.Pattern, ours: Callable[[str], bool]) -> Iterator[tuple[str, str]]:
    """The parts of `page` that begin with a line that matches `start`."""
    marks = [m for m in start.finditer(page) if ours(m[m.lastindex])]
    for m, after in zip_longest(marks, marks[1:]):
        yield m[m.lastindex], page[m.end() : after.start() if after else len(page)]


def paragraphs(text: str, indented: bool = False) -> list[str]:
    """Joins the lines that a printed page cut. A paragraph ends at a blank
    line or, where a book indents its first lines instead, at a deeper line."""
    out: list[str] = []
    fresh, margin, marked = True, 0, False
    for line in text.split("\n"):
        turned = line.startswith("\f")
        line = line.lstrip("\f")
        if not (words := flat(line.replace("\u00ad", ""))):
            fresh = fresh or not turned
            continue
        indent = len(line) - len(line.lstrip())
        if turned and out:  # a page break is not a paragraph break in the middle of a sentence
            fresh = fresh and out[-1].endswith((".", ";", ":"))
        before, marked = marked, bool(re.match(r"\([a-zA-Z0-9]{1,5}\)\s|(?:\d{1,3}|[A-Za-z]|[IVXL]{1,5})\.\s", words))
        if fresh or marked and (before or indent != margin or out[-1].endswith((":", ";"))) or indented and indent > margin + 1 or not out:
            out.append(words)
        elif re.search(r"[a-z]-$", out[-1]) and re.match(r"[a-z]", words) and indented:
            # "adver-/tisement" is one word; "community-/based" keeps its hyphen.
            pair = re.search(r"\w+-$", out[-1])[0] + re.match(r"\w+", words)[0]
            out[-1] = (out[-1] if pair in text else out[-1][:-1]) + words
        else:
            out[-1] += " " + words
        fresh, margin = False, indent
    return out


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _word_run(el) -> str:
    """The text under a paragraph or run of a Word file, without the words struck out of it."""
    signs = {f"{_W}tab": " ", f"{_W}br": " ", f"{_W}noBreakHyphen": "-"}  # a hyphen that must not break is an element
    return "".join(t.text or "" if t.tag == f"{_W}t" else signs[t.tag] for t in el.iter(f"{_W}t", *signs) if not _struck_run(t.getparent()))


def _struck_run(run) -> bool:
    marks = (mark for name in ("strike", "dstrike") if (mark := run.find(f"{_W}rPr/{_W}{name}")) is not None)
    return any(mark.get(f"{_W}val") not in ("false", "0", "off") for mark in marks)


def word_paragraphs(path: Path) -> list[tuple[str, str]]:
    """Each paragraph of a Word file: the bold words it opens with, and all of it."""
    with zipfile.ZipFile(path) as z:
        root = etree.fromstring(z.read("word/document.xml"), etree.XMLParser(huge_tree=True))
    out = []
    for p in root.iter(f"{_W}p"):
        bold, words, opening = "", "", True
        for r in p.iter(f"{_W}r"):
            text = _word_run(r)
            b = r.find(f"{_W}rPr/{_W}b")
            opening = opening and (b is not None and b.get(f"{_W}val") not in ("false", "0") or not text.strip())
            bold += text if opening else ""
            words += text
        if words := flat(words):
            out.append((flat(bold), words))
    return out


def tidy_name(heading: str) -> str:
    """A heading as a heading: no closing full stop, no shouting."""
    heading = heading.strip(" .—–-")
    if not heading.isupper() or len(heading) < 5:
        return heading
    title = re.sub(r"(?<!\bPART )(?<!\bTITLE )(?<!\bCLASS )(?<!\bAPPENDIX )[A-Z][A-Z’']*", lambda m: m[0].lower() if m[0].lower() in _SMALL else m[0].capitalize(), heading)
    return re.sub(r"\b[IVX][ivx]+\b", lambda m: m[0].upper(), title[0].upper() + title[1:])


_SMALL = frozenset("a an and as at by for from in into of on or nor per the to under with".split())


def styled_paragraphs(path: Path) -> list[tuple[str, str]]:
    """Each paragraph of a Word file: the name of its style, and its words."""
    with zipfile.ZipFile(path) as z:
        root = etree.fromstring(z.read("word/document.xml"), etree.XMLParser(huge_tree=True))
    out = []
    for p in root.iter(f"{_W}p"):
        style = p.find(f"{_W}pPr/{_W}pStyle")
        words = flat(_word_run(p))
        if words:
            out.append((style.get(f"{_W}val") if style is not None else "", words))
    return out
