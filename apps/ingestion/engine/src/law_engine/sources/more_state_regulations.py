"""Readers for more states' regulations, in the way of state_regulations.py,
which lists every state's book in `BOOKS`."""

from __future__ import annotations

import re
import subprocess
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from urllib.parse import urljoin

from lxml import html

from law_engine.model import Level
from law_engine.sources.constitution_text import html_lines
from law_engine.sources.regulation_text import GONE, Rule, Shelf, flat, join_marks, lines_of, styled_paragraphs, tidy_name, tree


def washington(shelf: Shelf) -> Iterator[Rule]:
    index = "https://app.leg.wa.gov/wac/"
    read = set()
    for row in tree(shelf.fetch(index)).xpath("//td[a[contains(@href, 'cite=')]]"):
        title = Level("title", row.xpath("a/@href")[0].split("cite=")[1], flat(row.xpath("string(following-sibling::td[1])")))
        for cell in tree(shelf.fetch(f"{index}default.aspx?cite={title.num}")).xpath("//div[@id='contentWrapper']//td[a[contains(@href, 'cite=')]]"):
            chapter = Level("chapter", flat(cell.text_content()), flat(cell.xpath("string(following-sibling::td[1])")).rstrip("."))
            if chapter.num in read:  # some titles list their chapters twice
                continue
            read.add(chapter.num)
            if page := shelf.get(f"{index}default.aspx?cite={chapter.num}&full=true"):
                yield from washington_chapter(shelf, page.read_text("utf-8"), (title, chapter))
            else:  # a few chapters are too long for the site to serve in one piece
                shelf.unread.pop()
                yield from washington_sections(shelf, f"{index}default.aspx?cite=", (title, chapter))


def washington_sections(shelf: Shelf, site: str, path: tuple[Level, ...]) -> Iterator[Rule]:
    chapter = shelf.fetch(site + path[-1].num).read_text("utf-8")
    for number, name in re.findall(rf"<td[^>]*>({re.escape(path[-1].num)}-[\w-]+)</td><td[^>]*>([^<]*)</td>", chapter):
        shelf.listed.add(number)
        if page := shelf.get(site + number):
            section = page.read_text("utf-8").split("id='contentWrapper'", 1)[-1].partition(">")[2].split('<div id="ContentPlaceHolder1')[0]
            yield from washington_chapter(shelf, f"id='contentWrapper'><a name='{number}'></a><h3>{number}</h3><h3>{name}</h3>{section}", path)


def washington_chapter(shelf: Shelf, page: str, path: tuple[Level, ...]) -> Iterator[Rule]:
    contents, *parts = re.split(r"<a name='([^']+)' ?></a>", page.split("id='contentWrapper'", 1)[-1])
    shelf.listed.update(re.findall(r'href="#([\w.-]+)">HTML</a>', contents))
    for number, part in zip(parts[::2], parts[1::2]):
        heads = re.findall(r"<h3>(.*?)</h3>", part, re.S)
        heading = flat("".join(html_lines(f"<div>{heads[1]}</div>".encode(), "/*"))).rstrip(".") if len(heads) > 1 else ""
        body = part.split("</h3>", len(heads[:2]))[-1]
        # The history, in brackets, and the reviser's notes come after the text.
        body = re.split(r'<div style="margin-top:15pt;margin-bottom:0pt;">\s*\[|<h3>\s*(?:Reviser|NOTES?\b)', body)[0]
        text = "\n".join(join_marks(html_lines(f"<div>{body}</div>".encode(), "/*")))
        if not text or GONE.match(heading):
            shelf.gone.add(number)
        else:
            yield Rule(number, heading, text, path, f"https://app.leg.wa.gov/wac/default.aspx?cite={number}")


def alaska(shelf: Shelf) -> Iterator[Rule]:
    site = "https://www.akleg.gov/basis/aac.asp"
    contents = lambda key: shelf.fetch(f"{site}?media=js&type=TOC&title={key}").read_text("cp1252")  # noqa: E731
    for num, name in re.findall(r"loadTOC\(' *(\d+)'\)\"[^>]*> *Title \d+ +([^<]+)", shelf.fetch(site).read_text("cp1252")):
        title, listing = Level("title", num, flat(name)), contents(num)
        for part in re.findall(rf'loadTOC\("({num}p[1-9]\d*)"\)', listing):  # a long title lists its parts first
            listing += contents(part)
        for chapter, called in re.findall(rf'loadTOC\("({num}\.\d+)"\)[^>]*><b> *Chapter [^.]+\.? *([^<]*)', listing):
            path = (title, Level("chapter", chapter.split(".")[1], flat(re.sub(r"\s*\([^()]*AAC[^()]*\)\s*$", "", called)).rstrip(".")))
            shelf.listed.update(f"{num} AAC {n}" for n in re.findall(rf'aac\.asp#{num}\.(\d+\.\d+)"', contents(chapter)))
            if page := shelf.get(f"{site}?media=print&secStart={chapter}&secEnd={chapter}"):
                yield from alaska_chapter(shelf, page.read_text("cp1252"), path)


def alaska_chapter(shelf: Shelf, page: str, path: tuple[Level, ...]) -> Iterator[Rule]:
    group: tuple[Level, ...] = ()
    for part in re.split(r'(?=<b><a name="[\d.]+(?: article\w+)?"></a>)', page):
        lines = html_lines(f"<div>{part}</div>".encode(), "/*")
        if m := re.match(r"Article (\w+)$", lines[0] if lines else ""):
            group = (Level("article", m[1], lines[1].rstrip(".") if len(lines) > 1 else ""),)
        if not lines or not (m := re.match(r"(\d+ AAC \d+\.\d+)\.?\s*(.*)", lines[0])):
            continue
        head, _, body = part.partition("</b></a></b>")
        heading = flat("".join(html_lines(f"<div>{head}</div>".encode(), "/*"))).removeprefix(m[1]).strip(" .")
        text = "\n".join(join_marks(html_lines(re.sub(r"\s*\n", "<br>", f"<div>{body}</div>").encode(), "/*")))
        if not text or GONE.match(heading) or GONE.match(text) and len(text) < 200:
            shelf.gone.add(m[1])
        else:
            yield Rule(m[1], heading, text, (*path, *group), f"https://www.akleg.gov/basis/aac.asp#{m[1].replace(' AAC ', '.')}")


def louisiana(shelf: Shelf) -> Iterator[Rule]:
    index = "https://www.doa.la.gov/doa/osr/louisiana-administrative-code/"
    seen = set()
    for a in tree(shelf.fetch(index)).xpath("//a[contains(@href, '/media/') and contains(@href, '.docx')]"):
        if (m := re.match(r"Title (\d+)", flat(a.text_content()))) and a.get("href") not in seen:
            seen.add(a.get("href"))
            url = urljoin(index, a.get("href"))
            if page := shelf.get(url):
                yield from louisiana_title(shelf, styled_paragraphs(page), m[1], url)


def louisiana_title(shelf: Shelf, page: list[tuple[str, str]], title: str, url: str) -> Iterator[Rule]:
    levels = {"title": Level("title", title, "")}
    order = ("title", "part", "book", "subpart", "chapter", "subchapter")
    rule: Rule | None = None
    body: list[str] = []
    part = ""
    read: set[str] = set()

    def finish() -> Iterator[Rule]:
        if rule and (not body or GONE.match(rule.heading) or GONE.match(body[0]) and len(body) == 1 and len(body[0]) < 200):
            shelf.gone.add(rule.number)
        elif rule:
            rule.text = "\n".join(body)
            read.add(rule.number)
            yield rule

    # The contents come first, and end with the last section before the first one that has the style of one.
    first = next((i for i, (style, words) in enumerate(page) if style == "Section" and words.startswith("§")), len(page))
    start = 1 + max((i for i, (_, words) in enumerate(page[:first]) if words.startswith("§")), default=-1)
    for _, words in page[:start]:
        if m := re.match(r"Part ([IVXLC]+)\b", words):
            part = m[1]
        elif (m := re.match(r"§\s*(\d+[A-Z]?)\b\.?\s*(.*)", words)) and not re.search(r"(?i)\b(repealed|reserved)\b", m[2]):
            shelf.listed.add(f"{title}:{part}.{m[1]}" if part else f"{title}:{m[1]}")

    for style, words in page[start:]:
        words = re.sub(r"^(Part [IVXLC]+\..*?)\s*Subpart \d+\. .*", r"\1", words)
        is_level = "part" in style.lower() or style.lower() in order or style in ("Title2", "Section") and len(words) < 200
        if m := re.match(r"(Part(?= [IVXLC]+\b)|Book|Subpart|Chapter|Subchapter)\s+([IVXLC]+|\d+\w*|[A-Z]+)\b[.:]?\s*(.*)", words) if is_level else None:
            yield from finish()
            rule, body = None, []
            kind = m[1].lower()
            for lower in order[order.index(kind) :]:
                levels.pop(lower, None)
            levels[kind] = Level(kind, m[2], m[3].rstrip("."))
        elif style == "Title2" and not levels["title"].name:
            levels["title"] = Level("title", title, tidy_name(words))
        elif m := re.match(r"§\s*(\d+[A-Z]?)\b\.?\s*(.*)", words) if style == "Section" else None:
            yield from finish()
            within = levels["part"].num if "part" in levels else ""
            number = f"{title}:{within}.{m[1]}" if within else f"{title}:{m[1]}"
            rule, body = Rule(number, m[2].rstrip("."), "", tuple(levels[k] for k in order if k in levels), url), []
        elif rule and not style.endswith("Note") and not re.match(r"(AUTHORITY|HISTORICAL|EDITOR.S) NOTE", words):
            body.append(words)
    yield from finish()
    # The contents of the education title do not say which part a section is in.
    ends = {n.rpartition(".")[2] for n in read | shelf.gone if n.startswith(f"{title}:")}
    shelf.listed -= {n for n in shelf.listed if n.startswith(f"{title}:") and "." not in n and n.partition(":")[2] in ends}


def rhode_island(shelf: Shelf) -> Iterator[Rule]:
    index = "https://rules.sos.ri.gov/organizations"
    page = tree(shelf.fetch(index))
    names = {}
    for a in page.xpath("//a[contains(@href, '/Organizations/Title/') or contains(@href, '/Organizations/Chapter/')]"):
        names.setdefault(a.get("href").rsplit("/", 1)[1], tidy_name(flat(a.xpath("string(ancestor::td[1]/following-sibling::td[1])"))))
    for link in dict.fromkeys(page.xpath("//a/@href[contains(., '/Organizations/SubChapter/')]")):
        listing = tree(shelf.fetch(link))
        parts: dict[str, list[str]] = {}
        for a in listing.xpath("//a[contains(@href, '/regulations/Part/')]"):
            parts.setdefault(a.get("href").strip(), []).append(flat(a.text_content()))
        for url, words in parts.items():
            if part := shelf.get(url):
                yield from rhode_island_part(shelf, tree(part), names, url, re.sub(r"\s*\(\d+-RICR-[\d-]+\)$", "", words[-1]))


def rhode_island_part(shelf: Shelf, page: html.HtmlElement, names: dict[str, str], url: str, name: str) -> Iterator[Rule]:
    title, chapter, sub, part = url.rsplit("/", 1)[1].split("-")
    path = (Level("title", title, names.get(title, "")), Level("chapter", chapter, names.get(f"{title}-{chapter}", "")),
            Level("subchapter", sub, ""), Level("part", part, name))
    for head in page.xpath("//p[contains(@class, 'RICRHeading1')]"):
        m = re.match(r"\d+(\.\d+)\s*(.*)", flat("".join(head.itertext())))
        body = head.getnext()
        if m:
            # Now and then a part's rules are printed with another part's number.
            number = f"{title}-RICR-{chapter}-{sub}-{part}{m[1]}"
            text = "\n".join(re.sub(r"^(\(?\w{1,4}[.)]|(?:\d+\.){2,}\d+)(?=[^\s\d.])", r"\1 ", line) for line in lines_of(body)) if body is not None and body.tag == "section" else ""
            if not text or GONE.match(m[2]):
                shelf.gone.add(number)
            else:
                yield Rule(number, m[2].rstrip("."), text, path, url)


def missouri(shelf: Shelf) -> Iterator[Rule]:
    index = "https://www.sos.mo.gov/adrules/csr/csr.asp"
    for a in tree(shelf.fetch(index)).xpath("//a[contains(@href, 'csr/current/') and starts-with(normalize-space(.), 'Title')]"):
        title = re.match(r"Title (\d+) - (.*)", flat(a.text_content()))
        link = urljoin(index, a.get("href"))
        for b in tree(shelf.fetch(link)).xpath("//a[contains(@href, '.pdf')]"):
            m = re.search(rf"/{title[1]}c(\d+)-(\w+)\.pdf$", b.get("href"))
            if m and (page := shelf.get(url := urljoin(link, b.get("href")))):
                division, _, called = (b.get("aria-label") or "").partition("|")
                path = (Level("title", title[1], title[2]), Level("division", m[1], tidy_name(re.sub(r"(?i)^division \d+\s*[-–—]\s*", "", division.strip()).upper())),
                        Level("chapter", m[2], re.sub(r"(?i)^chapter \w+\s*[-–—]\s*", "", flat(called))))
                yield from missouri_chapter(shelf, missouri_lines(page), path, url)


@dataclass(slots=True)
class _Line:
    page: int
    top: int
    left: int
    end: int
    height: int
    bold: bool
    italic: bool
    text: str


def missouri_lines(pdf: Path) -> list[_Line]:
    """The lines of a chapter in reading order, with their place on the page
    and their type: a rule opens with a bold heading, a citation never does."""
    xml = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", "-enc", "UTF-8", str(pdf)], capture_output=True, check=True).stdout.decode("utf-8")
    out: list[_Line] = []
    for number, page in enumerate(xml.split("<page ")[1:]):
        for m in re.finditer(r'<text top="(-?\d+)" left="(-?\d+)" width="(-?\d+)" height="(\d+)"[^>]*>(.*?)</text>', page, re.S):
            top, left, width, height = map(int, m.groups()[:4])
            text = unescape(re.sub(r"</?[a-z][^>]*>", "", m[5]))
            if not text.strip() or not 100 < top < 1118:  # the running head and foot
                continue
            last = out[-1] if out else None
            # One printed line can come in several pieces.
            if last and last.page == number and abs(last.top - top) <= 5 and -3 <= left - last.end < 40:
                last.text += (" " if left - last.end > 2 else "") + text
                last.end = left + width
            else:
                out.append(_Line(number, top, left, left + width, height, "<b>" in m[5], "<i>" in m[5], text))
    return out


def missouri_chapter(shelf: Shelf, lines: list[_Line], path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    stem = rf"{path[0].num} CSR {path[1].num}-{path[2].num}\."
    # The contents come first: "1 CSR 15-3.210 Computation of Time; Extensions ......5".
    body = next((i for i, x in enumerate(lines) if x.page and re.match(r"\s*title\s+\d+\s*[—–-]", x.text, re.I)), None)
    if body is None:
        body = next((i for i, x in enumerate(lines) if x.page), len(lines))
    marks = [i for i, x in enumerate(lines) if (x.bold or i < body) and re.match(rf"\s*{stem}\d+\b", x.text)]
    starts = [i for i in marks if i >= body]
    bold = {re.match(rf"\s*({stem}\d+)", lines[i].text)[1] for i in starts}
    for i, after in zip(marks, [*marks[1:], body]):
        if i < body:
            entry = flat(" ".join(x.text for x in lines[i : min(after, body, i + 5)]))
            if not re.search(r"(?i)\((?:rescinded|moved|transferred)|\breserved\b", entry):
                number, word = re.match(rf"({stem}\d+)\W*(\w*)", entry).groups()
                shelf.listed.add(number)
                if number not in bold:  # a few chapters set their headings in plain type
                    plain = rf"\s*{re.escape(number)}\s+{word}\b"
                    starts += [k for k in range(body, len(lines)) if re.match(plain, lines[k].text, re.I)][:1]
    starts.sort()
    known = Counter(w.lower() for x in lines for w in re.findall(r"[\w-]+(?=[\s.,;:)])", x.text))
    for i, after in zip(starts, [*starts[1:], len(lines)]):
        number, first = re.match(rf"\s*({stem}\d+)\s*(.*)", lines[i].text, re.S).groups()
        head, j = [first], i + 1
        while j < after and (lines[j].bold or not lines[i].bold and 0 < lines[j].top - lines[j - 1].top < 1.3 * lines[j].height) and not re.match(r"\s*(?:\(\d+\)|PURPOSE|AUTHORITY|PUBLISHER)", lines[j].text):
            head.append(lines[j].text)
            j += 1
        if not (heading := tidy_name(_unbroken(head, known))):  # a citation in bold, not a rule
            continue
        text = missouri_text(lines[j:after], known)
        if not text or GONE.match(heading) or GONE.match(text) or re.match(r"\((?:rescinded|moved|transferred)\b", text, re.I) or re.search(r"\(rescinded\b", heading, re.I):
            shelf.gone.add(number)
        else:
            yield Rule(number, heading, text, path, url)


def missouri_text(lines: list[_Line], known: Counter[str]) -> str:
    """The rule's paragraphs, up to the authority that closes it. A paragraph
    starts at an indent, after a gap, or at a numbered mark that follows an end."""
    parts: list[list[str]] = []
    last: _Line | None = None
    for x in lines:
        if re.match(r"\s*\*?(?:AUTHORITY|Auth(?:ority)?):", x.text):
            break
        ended = not last or re.search(r"[.;:—]\s*$|\b(?:and|or)\s*$", last.text)
        same = last and x.page == last.page and x.top > last.top
        if (not last or same and x.top - last.top > 1.7 * last.height and (ended or x.italic != last.italic)
                or same and ended and x.left - last.left > 6 and x.top - last.top > 5
                or ended and re.match(r"\s*\(?(?:\d{1,2}|[A-Za-z]{1,2}|[IVXivx]+)[.)]\s*\S", x.text)):
            parts.append([])
        parts[-1].append(x.text)
        last = x
    out = []
    for part in parts:
        if not re.match(r"\s*(?:PUBLISHER|EDITOR|REVISER)[’']?S NOTE", part[0]):
            out.append(_unbroken(part, known))
    return "\n".join(p for p in out if p)


def _unbroken(lines: list[str], known: Counter[str]) -> str:
    """The lines as one, with words that were split over two lines made whole."""
    text = ""
    for line in map(flat, lines):
        cut = re.search(r"([\w-]*[A-Za-z])-$", text)
        rest = re.match(r"[a-z]+", line)
        if cut and rest:
            whole, kept = (cut[1] + rest[0]).lower(), f"{cut[1]}-{rest[0]}".lower()
            split = known[kept] > known[whole] or cut[1].lower() in {"self", "cross", "all", "ex"} and not known[whole]
            text = (text if split else text[:-1]) + line
        else:
            text += (" " if text else "") + line
    return flat(text)
