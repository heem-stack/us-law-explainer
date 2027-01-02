"""Turns a constitution's web pages, PDF or RTF file into its sections.

Fifty states publish in fifty layouts, but nearly all come down to lines of
text in which one pattern starts an article and another starts a section. So
each state is a `Site`: where its pages are and what those two patterns look
like (state_constitutions.py lists them). `split` does the rest, and
`problems` names the numbers that are missing or repeated, the sign of a
heading the patterns did not see."""

from __future__ import annotations

import re
import subprocess
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import urljoin

from lxml import html
from striprtf.striprtf import rtf_to_text

_BLOCKS = frozenset("p div br li tr h1 h2 h3 h4 h5 h6 table section article ul ol dl dd dt pre blockquote center hr".split())
_IGNORED = frozenset("script style nav header footer noscript button select".split())
_SPACE = re.compile(r"[\s\u00a0\u2002-\u200b\ufeff]+")


@dataclass
class Page:
    url: str
    lines: list[str]


@dataclass
class Section:
    article: str  # "I", "1", "" when the state numbers sections straight through
    part: str
    article_name: str
    number: str  # "" for an article that has no sections
    heading: str | None
    text: str
    url: str


def _struck_out(el) -> bool:
    """Words the law no longer has, which some sites still show with a line through them."""
    return el.tag in ("del", "s", "strike") or bool(re.search(r"text-decoration[^;]*line-through", el.get("style") or ""))


def mark_struck_out(page: html.HtmlElement) -> html.HtmlElement:
    """Writes a style sheet's line-through onto the words it strikes, for `_struck_out` to see."""
    for sheet in page.xpath("//style[contains(., 'line-through')]"):
        for selector, rule in re.findall(r"([^{}]+)\{([^{}]*)\}", sheet.text or ""):
            if re.search(r"text-decoration[^;]*line-through", rule):
                for name in re.findall(r"\.([\w-]+)", selector):
                    for el in page.xpath("//*[contains(concat(' ', normalize-space(@class), ' '), $c)]", c=f" {name} "):
                        el.set("style", "text-decoration: line-through")
    return page


def html_lines(raw: bytes, root: str = "//body", skip: str | None = None) -> list[str]:
    """One line per block element of the first (or every) match of `root`."""
    try:
        page = raw.decode("utf-8")
    except UnicodeDecodeError:
        page = raw.decode("cp1252", "replace")
    tree = mark_struck_out(html.fromstring(re.sub(r"^\s*<\?xml[^>]*>", "", page)))
    if skip:
        for el in tree.xpath(skip):
            el.drop_tree()
    out: list[str] = []

    def walk(el) -> None:
        if isinstance(el.tag, str) and el.tag not in _IGNORED and not _struck_out(el):
            if el.tag in _BLOCKS:
                out.append("\n")
            preformatted = any(e.tag == "pre" for e in (el, *el.iterancestors()))
            add = lambda text: out.append(text or "" if preformatted else _SPACE.sub(" ", text or ""))  # noqa: E731
            add(el.text)
            for child in el:
                walk(child)
                add(child.tail)
            if el.tag in _BLOCKS:
                out.append("\n")

    for el in tree.xpath(root):
        walk(el)
    return [line for line in (_SPACE.sub(" ", x).strip() for x in "".join(out).replace("\u00ad", "").split("\n")) if line]


def pdf_lines(path: Path, *options: str) -> list[str]:
    done = subprocess.run(["pdftotext", "-enc", "UTF-8", "-nopgbrk", *options, str(path), "-"], capture_output=True, check=True)
    return [line for line in (_SPACE.sub(" ", x).strip() for x in done.stdout.decode("utf-8").replace("\u00ad", "").split("\n")) if line]


def rtf_lines(raw: bytes) -> list[str]:
    text = rtf_to_text(raw.decode("cp1252"), errors="ignore")
    return [line for line in (_SPACE.sub(" ", x).strip() for x in text.split("\n")) if line]


Get = Callable[..., Path]  # get(url) -> the downloaded file, cached


def one_html(url: str, root: str = "//body", skip: str | None = None):
    return lambda get: [Page(url, html_lines(get(url).read_bytes(), root, skip))]


def one_pdf(url: str, *options: str):
    return lambda get: [Page(url, pdf_lines(get(url), *options))]


def one_rtf(url: str):
    return lambda get: [Page(url, rtf_lines(get(url).read_bytes()))]


def many(urls: Iterable[str], root: str = "//body", skip: str | None = None):
    return lambda get: (Page(url, html_lines(get(url).read_bytes(), root, skip)) for url in urls)


def linked(
    index: str, *links: str, root: str = "//body", skip: str | None = None, address: tuple[str, str] = ("", ""), label: tuple[str, str] | None = None
):
    """The pages that `index` links to, in order. Each pattern in `links` is one
    level of links to follow. `address` rewrites a link; `label` makes an
    article line from the address, for pages that do not name their article."""

    def follow(get: Get, url: str, levels: tuple[str, ...]) -> Iterator[Page]:
        path = get(url)
        if not levels:
            pdf = path.read_bytes()[:5] == b"%PDF-"
            lines = pdf_lines(path) if pdf else html_lines(path.read_bytes(), root, skip)
            yield Page(url, ([re.sub(*label, url)] if label else []) + lines)
            return
        hrefs = (urljoin(url, a.strip()).split("#")[0] for a in html.fromstring(path.read_bytes()).xpath("//a/@href"))
        for link in dict.fromkeys(re.sub(*address, h) if address[0] else h for h in hrefs):
            if re.search(levels[0], link):
                yield from follow(get, link, levels[1:])

    return lambda get: follow(get, index, links)


# "Article IV, Section 2 of..." and "Article X was repealed" are sentences, not headings.
ARTICLE = r"(?i:article)\s+(?P<num>[IVXLC]+(?:-?[A-Z])?|\d+[A-Z]?)\b(?!\s*,|\s+[a-z])\s*[.:|\-—–]*\s*(?P<name>.*)$"
NUMBER = r"(?P<num>\d+(?:[\w\-/]|\.(?=\d))*(?:\(\w\))?)"
SECTION = rf"(?:Section|SECTION|Sec\.|SEC\.|§)\s*{NUMBER}\s*[.:]\s*(?P<rest>.*)$"


@dataclass
class Site:
    publisher: str
    url: str  # the page a reader can check
    load: Callable[[Get], Iterable[Page]]
    article: str = ARTICLE
    section: str = SECTION
    ordered: bool = False  # heed an article heading only if it is next in number (else it is a wrapped sentence)
    consecutive: bool = False  # the same for sections: one out of turn is quoted in another's text
    part: str | None = None  # a line that starts a part within an article, whose sections restart at 1 (a `rest` group is its first text)
    start: str | None = None  # ignore everything before the line that matches
    start_at: int = 1  # ... for the nth time: a table of contents often comes first
    stop: str | None = None  # and everything from this one on
    scrub: tuple[tuple[str, str], ...] = ()  # replacements within a line, made first
    drop: str | None = None  # page furniture and editors' notes: single lines
    notes: str | None = None  # a line that starts an editor's note, which runs to the next section
    omit: str | None = None  # sections whose heading matches: proposals that are not law
    # Where a section's heading is: 'line' (alone on the section line), 'next' (the line after),
    # 'sentence' (first sentence of the line), 'caps' (its capitals), 'dash' (up to a dash),
    # 'stop' (up to a full stop, over as many lines as that takes), None (has none).
    heading: str | None = "line"
    text: str | None = None  # how a section's text begins, where its heading runs on until then
    name_next: bool = False  # the article's name is on the line after its number
    wrapped: bool = False  # lines are cut to a page width, as in a PDF
    sections: int = 0  # how many we found when we last checked the result by hand
    cite: Callable[[Section], str] | None = None  # what follows "Const." when not "art. I, § 2"
    pause: float = 0.3  # seconds between two pages


def _join(lines: list[str], wrapped: bool) -> str:
    if not wrapped:
        return "\n".join(lines)
    out: list[str] = []
    prev = ""  # a line that stops well short of the margin ends its paragraph
    for line in lines:
        starts = re.match(r"\(?[0-9a-zA-Z]{1,4}[.)] |\([0-9a-zA-Z]{1,4}\)|[\[(](?:History|Amend|Added|As )", line)
        if out and not (starts or out[-1].endswith((".", ";", ":", ")")) and line[:1].isupper() and len(prev) < 60):
            glue = "" if re.search(r"[a-z]-$", out[-1]) else " "
            out[-1] = (out[-1][:-1] if not glue else out[-1]) + glue + line
        else:
            out.append(line)
        prev = line
    return "\n".join(out)


_HEADINGS = {
    "sentence": re.compile(r"(?P<head>.{3,250}?[a-z)\]'\"’”A-Z]\.)(?:\s*[—–-]+\s*|\s+|$)(?P<text>.*)$"),
    "dash": re.compile(r"(?P<head>.{3,400}?)\s*[—–]+-*\s*(?P<text>.*)$"),
    "caps": re.compile(r"(?P<head>[^a-z]{3,400}?[^a-z ]{2}\.)(?:\s*[—–-]+\s*|\s+|$)(?P<text>.*)$"),
}


def split(site: Site, pages: Iterable[Page]) -> list[Section]:
    """The constitution's sections, without the tables of contents that repeat
    their headings and the notes that stand where an older version stood."""
    sections = list(_split(site, pages))
    alike: dict[tuple[str, str, str], list[Section]] = {}
    headings: dict[str, Counter[str]] = {}
    for s in sections:
        alike.setdefault((s.article, s.part, s.number), []).append(s)
        headings.setdefault(s.article, Counter())[_letters(s.heading or s.text.split("\n")[0])] += 1
    left_out = set()
    for group in alike.values():
        for i, s in enumerate(group):  # a table of contents comes before what it lists
            later = group[i + 1 :]
            if _is_note(s) and not all(map(_is_note, group)):
                left_out.add(id(s))
            elif later or not s.number:
                others = headings[s.article] - Counter([_letters(s.heading or s.text.split("\n")[0])])
                if _lists(s, others) or any(_all_letters(s) in _all_letters(o) for o in later):
                    left_out.add(id(s))
    kept = [s for s in sections if id(s) not in left_out]
    for s, after in zip(kept, [*kept[1:], None]):
        # Words alone between an article's number and its first section are its name.
        if not s.number and after and after.article == s.article and after.number and _NAME.match(s.text):
            left_out.add(id(s))
            for o in kept:
                if o.article == s.article:
                    o.article_name = o.article_name or s.text.replace("\n", " ")
    return [s for s in kept if id(s) not in left_out]


_NAME = re.compile(r"(?!.*(?i:repealed))[^\[;:]{3,120}$", re.S)


def _is_note(s: Section) -> bool:
    return s.text.startswith("[") and s.text.endswith("]") and "\n" not in s.text


def _lists(s: Section, headings: Counter[str]) -> bool:
    """Whether most of a section's text is the headings of other sections."""
    lines = [_letters(line) for line in (s.heading or "", *s.text.split("\n"))]
    left = "".join(lines)
    for heading in sorted(headings, key=len, reverse=True):
        left = left.replace(heading, "") if len(heading) > 5 else left
    return len(s.text) < 3000 and (len(left) <= len("".join(lines)) / 2 or sum(x in headings for x in lines) > len(lines) / 2)


def _all_letters(s: Section) -> str:
    return _letters(f"{s.heading or ''}{s.text}")


def _letters(line: str) -> str:
    return re.sub(r"[\W\d_]+", "", line).lower()


def _split(site: Site, pages: Iterable[Page]) -> Iterator[Section]:
    article, section = re.compile(site.article), re.compile(site.section)
    part, start, stop, drop, notes, omit, begins = (
        p and re.compile(p) for p in (site.part, site.start, site.stop, site.drop, site.notes, site.omit, site.text)
    )
    scrub = [(re.compile(a), b) for a, b in site.scrub]
    unit = Section("", "", "", "", None, "", "")
    body: list[str] = []
    waiting = site.start_at if start else 0
    name_due = heading_due = noting = False

    def finish() -> Iterator[Section]:
        text = _join(body, site.wrapped)
        body.clear()
        if unit.heading and not text:  # a heading with nothing under it is the text
            text, unit.heading = unit.heading, None
        if text and (unit.number or unit.article) and not (omit and omit.search(unit.heading or text)):
            yield replace(unit, text=text)

    for page in pages:
        for line in page.lines:
            for pattern, replacement in scrub:
                line = pattern.sub(replacement, line).strip()
            if not line:
                continue
            if waiting:
                waiting -= bool(start.match(line))
                if waiting:
                    continue
            if stop and stop.match(line):
                yield from finish()
                return
            if drop and drop.match(line) and not name_due:
                continue
            m = section.match(line)
            if m and site.consecutive and unit.number and _roman(m["num"]) != _roman(unit.number) + 1:
                m = None
            if m:
                yield from finish()
                found = m.groupdict()
                rest = (found.get("rest") or "").strip()
                if found.get("art", unit.article) != unit.article:  # "Article 2, Section 1" starts both
                    unit = Section(found["art"], "", "", "", None, "", page.url)
                unit = replace(unit, number=m["num"], heading=None, url=page.url)
                name_due, noting, heading_due = False, False, site.heading == "next" and not rest
                if site.heading in ("line", "next", "stop"):
                    unit.heading = rest or None
                    heading_due = heading_due or bool(begins)
                    heading_due = heading_due or site.heading == "stop" and not rest.endswith((".", "]", ")"))
                elif site.heading and (cut := _HEADINGS[site.heading].match(rest)):
                    unit.heading, rest = cut["head"], cut["text"]
                    body += [rest] if rest else []
                elif rest:
                    body.append(rest)
            elif (m := article.match(line)) and not (site.ordered and int(m["num"]) != int(unit.article or 0) + 1):
                if m["num"] == unit.article and unit.number and not unit.part:
                    continue  # the running head of a printed page
                yield from finish()
                name = (m["name"] or "").strip()
                unit = Section(m["num"], "", name, "", None, "", page.url)
                name_due, heading_due, noting = site.name_next and not name, False, False
            elif part and (m := part.match(line)):
                if m["num"] == unit.part:
                    continue
                yield from finish()
                unit = replace(unit, part=m["num"], number="", heading=None)
                body += [rest] if (rest := m.groupdict().get("rest")) else []
            elif name_due:
                name_due = False
                if site.ordered and not line.isupper():
                    body.append(line)
                else:
                    unit.article_name = line
            elif heading_due and begins and (m := begins.match(line)):
                heading_due = False
                line = line[m.end("number") :].strip() if m["number"] else line
                body += [line] if line else []
            elif heading_due:
                unit.heading = f"{unit.heading} {line}" if unit.heading else line
                heading_due = bool(begins) or site.heading == "stop" and not line.endswith((".", "]"))
            elif notes and notes.match(line):
                noting = True
            elif not noting:
                body.append(line)
    yield from finish()


def _roman(numeral: str) -> int:
    values = [{"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}[c] for c in numeral]
    return sum(-v if v < max(values[i:]) else v for i, v in enumerate(values))


def problems(sections: list[Section]) -> list[str]:
    """Numbers that repeat, or that a run of sections skips."""
    out = []
    seen = Counter((f"{s.article} {s.part}".strip(), s.number) for s in sections)
    out += [f"{a} {n} appears {c} times" for (a, n), c in seen.items() if c > 1]
    by_article: dict[str, list[int]] = {}
    for s in sections:
        if m := re.match(r"\d+", s.number):
            by_article.setdefault(f"{s.article} {s.part}".strip(), []).append(int(m[0]))
    for a, numbers in by_article.items():
        if missing := sorted(set(range(1, max(numbers) + 1)) - set(numbers)):
            out.append(f"article {a or '-'} has no section {', '.join(map(str, missing[:12]))}")
    return out
