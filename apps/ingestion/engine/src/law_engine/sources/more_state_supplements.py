"""More states whose own sites hold sections that our main source leaves out.
state_supplements.py lists them and says how they are used."""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date
from urllib.parse import urljoin

from lxml import etree, html

from law_engine.model import Level
from law_engine.sources.regulation_text import GONE, Section, Shelf, flat, layout, lines_of, paragraphs, tidy_name, tree

# --- Utah


def utah(shelf: Shelf) -> Iterator[Section]:
    """One XML file for each title, named by its version in the list of titles."""
    index = "https://le.utah.gov/xcode/C_1800010118000101.html"
    for folder, version in re.findall(r'href="(Title[^"/]*/)[^"]*\?v=(\w+)"', shelf.fetch(index).read_text("utf-8")):
        if not (file := shelf.get(urljoin(index, f"{folder}{version}.xml"))):
            continue
        title = etree.fromstring(file.read_bytes(), etree.XMLParser(huge_tree=True))
        for el in title.iter("section"):
            number = el.get("number")
            path = tuple(Level(a.tag, a.get("number"), flat(a.findtext("catchline") or "")) for a in reversed(list(el.iterancestors())) if a.get("number"))
            lines = [""]
            _utah_lines(el, number, lines)
            chapter = next((p.num for p in path if p.kind == "chapter"), "")
            url = urljoin(index, f"{folder}Chapter{chapter.partition('-')[2]}/{number.rpartition('-')[0]}-S{number.rpartition('-')[2]}.html")
            yield Section(number, flat(el.findtext("catchline") or "").strip(" ."), url, path, "\n".join(filter(None, map(flat, lines))))


def _utah_lines(el: etree._Element, number: str, lines: list[str]) -> None:
    """Adds what the element says to the last line, and a new line for each subsection."""
    lines[-1] += el.text or ""
    for child in el:
        if child.tag == "subsection":
            lines.append(child.get("number").removeprefix(number).rpartition("(")[1] + child.get("number").rpartition("(")[2] + " ")
            _utah_lines(child, number, lines)
            lines.append("")
        elif child.tag in ("tab", "br", "p", "tr", "table"):
            lines.append("")
            _utah_lines(child, number, lines)
        elif child.tag not in ("histories", "catchline", "effdate", "enddate") and isinstance(child.tag, str):
            _utah_lines(child, number, lines)
            lines[-1] += " " if child.tag in ("td", "th") else ""
        lines[-1] += child.tail or ""


# --- Wyoming


def wyoming(shelf: Shelf) -> Iterator[Section]:
    """One PDF for each title."""
    for title in [*range(1, 43), 99]:
        url = f"https://wyoleg.gov/statutes/compress/Title{title:02d}.pdf"
        if not (file := shelf.get(url)):
            continue
        page = layout(file)
        # A blank line comes before a section, and not before a number that a sentence cites.
        marks = list(re.finditer(rf"(?:\A|(?<=\n)[ \t]*\n|\f)[ \t]*({title}(?:\.\d+)?-\d+(?:\.\d+)?-[A-Z]?\d+(?:\.\d+)?)\.[ \t]+(?=\S)", page, re.M))
        for m, after in zip(marks, [*marks[1:], None], strict=False):
            words = page[m.end() : after.start() if after else len(page)]
            head, *body = paragraphs(words)
            # The heading of what follows. Compacts have articles too, but words that end in a full stop after them.
            for i in range(len(body) - 1, -1, -1):
                if re.search(r"[.;:]$", body[i]):
                    break
                if re.match(r"(?:(?:CHAPTER|ARTICLE|PART|SUBCHAPTER|DIVISION) [\dA-Z.]+(?: |$)|(?:Part|Division|[A-Z]) ?\d*\. [A-Z])", body[i]):
                    body = body[:i]
            if body:  # at the foot of a page it runs on
                body[-1] = re.sub(r"(?<=[.;]) (?:CHAPTER|ARTICLE) [\d.]+ - [^a-z]+$", "", body[-1])
            name = re.match(r"(.*?[^.\s]{2,})\.(?:\s+(.*))?$", head)
            if re.match(r"(?i)(?:amended and |repealed and )?(?:renumbered|recreated|repealed|terminated|vetoed)\b", head):
                name, head, body = None, "Repealed", []
            text = [(name[2] or ""), *body] if name else [head, *body]
            chapter = m[1].split("-")[1]
            yield Section(m[1], name[1] if name else head[:60], url, (Level("title", str(title), ""), Level("chapter", chapter, "")), "\n".join(filter(None, text)))


# --- Louisiana


def louisiana(shelf: Shelf) -> Iterator[Section]:
    """The state numbers its lists: 67 to 71 are the codes, 77 to 130 the titles of the Revised Statutes."""
    books = {67: ("CC", "Civil Code", "La. C.C. art."), 68: ("CCP", "Code of Civil Procedure", "La. C.C.P. art."),
             69: ("CCrP", "Code of Criminal Procedure", "La. C.Cr.P. art."), 70: ("CE", "Code of Evidence", "La. C.E. art."),
             71: ("ChC", "Children's Code", "La. Ch.C. art."), **dict.fromkeys(range(77, 131), ("RS", "Louisiana Revised Statutes", "La. R.S."))}
    for folder, (book, title, cite) in books.items():
        url = f"https://legis.la.gov/legis/Laws_Toc.aspx?folder={folder}"
        for row in tree(shelf.fetch(url)).xpath("//tr[td/a[contains(@href, 'Law.aspx?d=')]]"):
            label, name = (flat(a.text_content()) for a in row.xpath("td/a")[:2])
            if not (m := re.fullmatch(r"(?:RS|CC|CCP|CCRP|CE|CHC) (\d+[.:]\d\S*|\d+)", label)) or book == "RS" and not re.search("[.:]", m[1]) or re.search(r"\[Blank|\bBlank\]", name):
                continue  # "RS 14" is the heading of title 14
            number = re.sub(r"^(\d+)\.(?=\d)", r"\1:", m[1]) if book == "RS" and ":" not in m[1] else m[1]
            path = (Level("code", book, title), *((Level("title", number.partition(":")[0], ""),) if book == "RS" else ()))
            yield Section(number, name, urljoin(url, row.xpath("td/a/@href")[0]), path, identifier=f"LA:{book}:{number}", citation=f"{cite} {number}")


def louisiana_section(shelf: Shelf, s: Section) -> None:
    if not (page := shelf.get(s.url)):
        return
    found = tree(page).xpath("//*[@id='ctl00_PageBody_LabelDocument']")
    lines = lines_of(found[0]) if found else []
    own = re.compile(rf"(?:Art\.\s*|§+\s*)?{re.escape(s.number.rpartition(':')[2])}\.\s+(.*)")
    at = next((i for i, line in enumerate(lines) if own.match(line)), None)
    if at is None:
        return
    # A note on which version is in force can stand above the number. Anything else there is the heading of a chapter.
    notes = [line for line in lines[:at] if line.startswith("NOTE:")]
    name = own.match(lines[at])[1]
    s.name = name.strip(" .")
    body = notes + lines[at + 1 :]
    s.void = not body and bool(not name or GONE.search(name) or re.match(r"\[?Blank", name))
    s.text = "\n".join(body)


# --- Maine


_MAINE_LEVELS = ("title", "part", "chapter", "subchapter", "article", "subpart")
# A note in the heading, in capitals, says what became of the section.
_MAINE_GONE = re.compile(r"\((?:REPEALED|REALLOCATED TO|RENUMBERED|RECODIFIED|EXPIRED|DELETED|PLACEHOLDER)\b(?!:? \d)")
_MAINE_ENDS = re.compile(r"\((?:[^()]*;\s*)?WHOLE SECTION TEXT (?:EFFECTIVE UNTIL|REPEALED) (\d+)/(\d+)/(\d+)")


def maine(shelf: Shelf) -> Iterator[Section]:
    """A page for each title lists its chapters, and a page for each chapter its sections."""
    index = "https://legislature.maine.gov/statutes/"
    for title in dict.fromkeys(tree(shelf.fetch(index)).xpath("//a[contains(@href, 'ch0sec0.html')]/@href")):
        title = urljoin(index, title)
        path: dict[str, Level] = {}
        for el in tree(shelf.fetch(title)).xpath("//div[@class='title_heading'] | //h2[contains(@class, 'heading_')] | //div[contains(@class, 'MRSChapter_toclist')]/a"):
            words = flat(el.text_content())
            if el.tag != "a":
                path = _maine_path(path, words)
            # "(REPEALED)" is on most old chapters, and their sections are then repealed too.
            elif not words.endswith("(REPEALED)") and (page := shelf.get(chapter := urljoin(title, el.get("href")))):
                yield from _maine_chapter(tree(page), _maine_path(path, words), chapter)


def _maine_path(path: dict[str, Level], words: str) -> dict[str, Level]:
    if not (m := re.match(r"(Title|Chapter|Subchapter|Article|Part|Subpart) ([\w.-]+): (.*)", words)):
        return path
    kind = m[1].lower()
    above = {k: v for k, v in path.items() if k in _MAINE_LEVELS[: _MAINE_LEVELS.index(kind)]}
    return above | {kind: Level(kind, m[2], tidy_name(re.sub(r"\s*\(.*\)$", "", m[3])))}


def _maine_chapter(page: html.HtmlElement, path: dict[str, Level], url: str) -> Iterator[Section]:
    for el in page.xpath("//h2[contains(@class, 'heading_')] | //div[contains(@class, 'MRSSection_toclist')]/a"):
        words = flat(el.text_content())
        if el.tag != "a":
            path = _maine_path(path, words)
        elif m := re.match(r"([\w-]+) §([^\s.]+(?:\.\d+)?)\.?\s*(.*)", words):
            name = m[3].strip(" .")
            ends = _MAINE_ENDS.search(name)
            gone = _MAINE_GONE.search(name) or ends and date(2000 + int(ends[3]) % 100, int(ends[1]), int(ends[2])) <= date.today()
            yield Section(f"{m[1]}:{m[2]}", name, urljoin(url, el.get("href")), tuple(path.values()), "" if gone else None,
                          identifier=f"ME:MRS:{m[1]}:{m[2]}", citation=f"Me. Rev. Stat. tit. {m[1]}, § {m[2]}")


def maine_section(shelf: Shelf, s: Section) -> None:
    if not (page := shelf.get(s.url)):
        return
    lines = []
    for el in tree(page).xpath("//div[contains(concat(' ', @class, ' '), ' MRSSection ')]"):
        for heading in el.xpath(".//*[contains(@class, 'heading_section')]"):
            s.name = re.sub(r"^§\S+\s+", "", flat(heading.text_content())).strip(" .")
            heading.drop_tree()
        words = lines_of(el)
        cut = words.index("SECTION HISTORY") if "SECTION HISTORY" in words else len(words)
        lines += words[:cut]
        s.void = not lines and "(RP)" in " ".join(words[cut:])  # its history says that it was repealed
    s.void = s.void or bool(re.match(r"\((?:REALLOCATED|REPEALED|DELETED)\)", " ".join(lines)))
    s.text = "\n".join(lines)


# --- Vermont: only the charters of its towns and the governor's orders, which are printed as appendices


def vermont(shelf: Shelf) -> Iterator[Section]:
    site = "https://legislature.vermont.gov/statutes/"
    for title in ("03", "10", "16", "24"):
        url = f"{site}title/{title}APPENDIX"
        page = tree(shelf.fetch(url))
        number = title.lstrip("0")
        for a in page.xpath("//a[contains(@href, '/statutes/chapter/')]"):
            chapter = a.get("href").rpartition("/")[2]
            m = re.match(r"Chapter\s+(\S+)\s*:\s*(.*)", flat(a.text_content()))
            full = f"{site}fullchapter/{title}APPENDIX/{chapter}"
            if not m or not (text := shelf.get(full)):
                continue
            path = (Level("title", f"{number} Appendix", ""), Level("chapter", m[1].lstrip("0"), tidy_name(m[2])))
            for item in tree(text).xpath("//ul[contains(@class, 'statutes-list')]/li[.//b]"):
                lines = lines_of(item)
                if not (h := re.match(r"§+\s*(\d[\w.-]*?)\.?\s+(.*)", lines[0])) and not (h := re.match(r"(?:Executive Order No\.|No\.)\s*([\w.-]+)\s*(.*)", lines[0], re.I)):
                    continue
                num = f"{number} App.:{path[1].num}:{h[1]}"
                yield Section(num, h[2].strip(" .[]"), full, path, "\n".join(lines[1:]),
                              identifier=f"VT:VSA-APP:{number}:{path[1].num}:{h[1]}", citation=f"Vt. Stat. Ann. tit. {number} App. ch. {path[1].num}, § {h[1]}")


# --- Oregon


def oregon(shelf: Shelf) -> Iterator[Section]:
    """One page for each chapter. A section whose words are about to change is
    printed again, after a note that says when the change takes effect; we
    keep both, with the note between them."""
    site = "https://www.oregonlegislature.gov/bills_laws/ors/"
    for chapter in oregon_chapters(shelf):
        url = f"{site}ors{chapter}.html"
        if not (file := shelf.get(url)):
            continue
        page = tree(file, "cp1252")
        names = [flat(p.text_content()) for p in page.xpath("//p")]
        title = next((m[1] for n in names if (m := re.match(rf"Chapter 0*{chapter.lstrip('0')}\s*[-—–]+\s*(.*)", n))), "")
        path = (Level("chapter", chapter.lstrip("0"), tidy_name(title)),)
        now, lines = None, []

        def done():
            while lines and lines[-1][1]:  # the headings of what follows
                lines.pop()
            now.text = "\n".join(words for words, _ in lines)
            if not now.name and now.text.startswith("["):  # only the history of a section that was repealed or renumbered
                now.text = ""
            return now

        for p in page.xpath("//p"):
            words, bold = flat(p.text_content()), flat("".join(p.xpath(".//b//text()")))
            if not words:
                continue
            m = re.match(rf"({re.escape(chapter.lstrip('0'))}\.\d+)\.?\s*(.*)", bold)
            if m and words.startswith(m[1]) and not (now and now.number == m[1]):
                if now:
                    yield done()
                now = Section(m[1], m[2].strip(" ."), url, path)
                lines = [(rest, False)] if (rest := flat(words[len(m[0]) :])) else []
            elif now:
                lines.append((words, p.get("align") == "center" or words.isupper() and len(words) > 5 or bool(re.fullmatch(r"\([A-Z][^()]{4,}\)|CHAPTERS? \d.*\]", words))))
        if now:
            yield done()


def oregon_chapters(shelf: Shelf) -> Iterator[str]:
    """The state's index gives the chapters of each title only as "Chapters
    1-10". The first page of a title, above its first line, names them all."""
    index = "https://www.oregonlegislature.gov/bills_laws/Pages/ORS.aspx"
    titles = dict.fromkeys(re.findall(r'"ORS_x0020_Chapter": "[^"]*?Chapters? (\d+[A-Z]?)[^"]*"', shelf.fetch(index).read_text("utf-8", "replace")))
    for first in titles:
        file = shelf.fetch(f"https://www.oregonlegislature.gov/bills_laws/ors/ors{_padded(first)}.html")
        for p in tree(file, "cp1252").xpath("//p"):
            words = flat(p.text_content())
            if words.startswith("___"):
                break
            if m := re.match(r"(?:Chapter )?(\d+[A-Z]?)\. \S", words):
                yield _padded(m[1])


def _padded(chapter: str) -> str:
    digits = re.match(r"\d+", chapter)[0]
    return digits.zfill(3) + chapter[len(digits) :]
