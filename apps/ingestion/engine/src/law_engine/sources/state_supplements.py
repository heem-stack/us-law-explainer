"""Sections that the open state codes leave out, from each state's own site.

The compiler of those codes holds a section back when two copies of it differ:
often because the state prints it twice, as it is now and as it will be. That
takes out some of the laws people ask about most, such as drunk driving in
Kentucky and theft in Kansas. Here we read the state's own list of sections,
and fetch the ones we do not have."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from hashlib import sha1
from pathlib import Path
from urllib.parse import urljoin

from lxml import html

from law_engine.fetch import fetch
from law_engine.model import LawRecord, Level, Source
from law_engine.sources import more_state_supplements as more
from law_engine.sources.regulation_text import GONE, Section, Shelf, flat, join_marks, layout, lines_of, paragraphs, tidy_name, tree


@dataclass(slots=True, frozen=True)
class Site:
    sections: Callable[[Shelf], Iterator[Section]]
    read: Callable[[Shelf, Section], None] | None  # fills in the text, and a better name
    name: str
    publisher: str
    url: str
    identifier: str
    cite: str
    listed: int  # how many sections the list had when we last checked it by hand
    pause: float = 1.0
    headings: bool = True  # False where our main source leaves the publisher's headings out


def _gone(name: str) -> bool:
    """Whether a name stands for no law: "Repealed", or "2-9-20 to 2-9-24. Repealed"."""
    return bool(GONE.match(re.sub(r"^(?:\d[\w.:-]*|to|and|through|\W)+", "", name)))


def _links(page, pattern: str, url: str) -> Iterator[tuple[str, str]]:
    seen = set()
    for a in page.xpath("//a[@href]"):
        if re.search(pattern, a.get("href")) and (to := urljoin(url, a.get("href").strip())) not in seen and (words := flat(a.text_content())):
            seen.add(to)
            yield to, words


# --- Kansas

def kansas(shelf: Shelf) -> Iterator[Section]:
    site = "https://www.kslegislature.gov/b2025_26/laws/"
    for chapter, c in _links(tree(shelf.fetch(site)), r"_chapter/$", site):
        if int(chapter.rstrip("/").rpartition("/")[2][:3]) > 89:  # the constitutions, printed beside the statutes
            continue
        for article, a in _links(tree(shelf.fetch(chapter)), r"_article/$", chapter):
            for link in tree(shelf.fetch(article)).xpath("//a[contains(@href, '_k/')][b]"):
                number, name = flat(link.findtext("b")), flat(link.text_content())
                path = (Level("chapter", number.partition("-")[0], c), Level("article", "", a))
                yield Section(number, name.removeprefix(number).strip(" -"), urljoin(article, link.get("href")), path)


def kansas_section(shelf: Shelf, s: Section) -> None:
    if not (page := shelf.get(s.url)):
        return
    found = tree(page).xpath("//*[@id='statute-body' or contains(concat(' ', @class, ' '), ' statute-body ')]")
    body = []
    begun = False  # what comes before the section's number is the site's own
    for el in found[0] if found else ():
        begun = begun or bool(el.xpath(".//span[@class='stat_5f_number']")) or flat(el.text_content()).startswith(s.number)
        if not begun:
            continue
        # The history closes the law; the revisor's notes and case summaries come after it.
        if "hist" in (el.get("class") or "") or _KANSAS_NOTES.match(flat(el.text_content())):
            break
        for number in el.xpath(".//span[@class='stat_5f_number']"):
            number.drop_tree()
        for caption in el.xpath(".//span[@class='stat_5f_caption']"):
            s.name = flat(caption.text_content()).rstrip(".")
            caption.drop_tree()
        body += lines_of(el)
    if body:
        body[0] = re.sub(rf"^{re.escape(s.number)}\.?\s*(?:{re.escape(s.name)}\.?)?\s*", "", body[0])
    s.text = "\n".join(join_marks([line for line in body if line]))


_KANSAS_NOTES = re.compile(r"(?:History:|Source or prior law|Revisor.s Note|Law Review and Bar Journal|Cross References|Attorney General.s Opinions|"
                           r"CASE ANNOTATIONS|(?:Previous )?Annotations|KANSAS COMMENT|OFFICIAL.{0,20} COMMENT)", re.I)


# --- Nevada

def nevada(shelf: Shelf) -> Iterator[Section]:
    index = "https://www.leg.state.nv.us/nrs/"
    for url, _ in _links(tree(shelf.fetch(index), "cp1252"), r"^NRS-\w+\.html$", index):
        if page := shelf.get(url):
            yield from nevada_chapter(tree(page, "cp1252"), url)


def nevada_chapter(page, url: str) -> Iterator[Section]:
    top = page.xpath("//p[@class='Chapter']")
    title = flat(top[0].text_content()) if top else ""
    m = re.match(r"CHAPTER\s+(\w+)\s*[-–—]*\s*(.*)", title, re.I)
    chapter = Level("chapter", m[1], tidy_name(m[2])) if m else Level("chapter", "", title)
    section: Section | None = None
    body: list[str] = []

    def done() -> Iterator[Section]:
        if section:
            section.text = "\n".join(join_marks(body)).replace("Ê", "→")  # an arrow, in the font the state uses
            yield section

    for el in page.xpath("//body//*[self::p or self::table][not(ancestor::table)]"):
        kind = el.get("class") or ""
        if kind.startswith("SectBody") and (number := flat("".join(el.xpath(".//span[@class='Section']//text()")))) and re.match(r"\d", number):
            yield from done()
            leads = el.xpath(".//span[@class='Leadline']")
            name = flat("".join(x.text_content() for x in leads)).rstrip(".")
            section = Section(number, name, f"{url}#NRS{number.replace('.', 'Sec')}", (chapter,))
            for x in (*leads, *el.xpath(".//span[@class='Section' or @class='Empty']")):
                x.drop_tree()
            body = lines_of(el)
        elif kind.startswith(("COHead", "COLead", "DocHeading", "Chapter")):
            if not kind.startswith("COLead"):
                yield from done()
                section, body = None, []
        elif section and kind != "SourceNote":
            body += lines_of(el)
    yield from done()


# --- Kentucky

def kentucky(shelf: Shelf) -> Iterator[Section]:
    index = "https://apps.legislature.ky.gov/law/statutes/"
    chapter = None
    for a in tree(shelf.fetch(index)).xpath("//a[contains(@href, 'chapter.aspx?id=')]"):
        url, words = urljoin(index, a.get("href")), flat(a.text_content())
        if words.startswith("Chapter titles"):  # a note about headings, which links to chapter 446
            continue
        if m := re.match(r"CHAPTER (\w+)\s*(.*)", words):
            chapter = m[1], tidy_name(m[2])
            path = (Level("chapter", *chapter),)
        elif chapter and (m := re.match(r"(Sub\w+|Article|Part)\s+([\w.]+?)\.?\s+(.*)", words, re.I)):  # a part of the chapter above it, on a page of its own
            path = (Level("chapter", *chapter), Level(m[1].lower(), m[2], tidy_name(m[3])))
        else:  # the rules of evidence
            chapter = None
            continue
        for link in tree(shelf.fetch(url)).xpath("//a[@class='statute'][@href]"):
            number, _, name = flat(link.text_content()).partition(" ")
            if number.startswith("."):
                yield Section(chapter[0] + number, name.strip(" ."), urljoin(url, link.get("href")), path)


def kentucky_section(shelf: Shelf, s: Section) -> None:
    if not (file := shelf.get(s.url)):
        return
    text = re.split(r"\n\s*(?:Effective: |History: |Catchline at repeal: |Legislative Research Commission Note)", layout(file), maxsplit=1)[0]
    parts = paragraphs(text.strip())
    whole = "\n".join(parts).removeprefix(s.number).strip()
    # The heading runs into the text without a mark, but the list gives it alone.
    pattern = r"\s+".join(re.escape(w) for w in s.name.split())
    if m := re.match(rf"{pattern}\s*\.?\s*", whole):
        whole = whole[m.end():]
    s.text = whole


# --- Hawaii

def hawaii(shelf: Shelf) -> Iterator[Section]:
    root = "https://data.capitol.hawaii.gov/hrscurrent/"
    for volume, _ in _links(tree(shelf.fetch(root)), r"/Vol\d\d_[^/]+/$", root):
        for folder, _ in _links(tree(shelf.fetch(volume)), r"/HRS\w+/$", volume):
            chapter = folder.rstrip("/").rpartition("/HRS")[2].lstrip("0")
            for url, name in _links(tree(shelf.fetch(folder)), r"/HRS_[\w-]+-\w[\w-]*\.htm$", folder):
                yield Section(hawaii_number(name), "", url, (Level("chapter", chapter),))


def hawaii_number(file: str) -> str:
    """HRS_0431-0010A-0116.htm is section 431:10A-116, HRS_0235-0110_0009_0001.htm is 235-110.91."""
    plain = []
    for part in file.removeprefix("HRS_").removesuffix(".htm").split("-"):
        whole, *decimals = (p.lstrip("0") or "0" for p in part.split("_"))
        plain.append(".".join(filter(None, (whole, "".join(decimals)))))
    return "-".join([":".join(plain[:-1]), plain[-1]])


def hawaii_section(shelf: Shelf, s: Section) -> None:
    if not (page := shelf.get(s.url)):
        return
    body: list[str] = []
    started = False
    # The file's name gives the number; the page may leave no space after it. A rule of evidence goes by its last part.
    opening = re.compile(rf"[\W_]*(?:{re.escape(s.number)}|Rule\s+{re.escape(s.number.rpartition('-')[2])})(?![\d.]*\d)[\s\].]*", re.I)
    for el in tree(page).xpath("//body//*[self::p or self::table][not(ancestor::table)]"):
        if not started:
            if not (opening.match(_plain_hyphens(flat(el.text_content())))):
                continue
            started, name = True, ""
            for bold in el.xpath(".//b"):  # the number and heading, in one piece or many
                name += bold.text_content() + (" " if (bold.tail or "").isspace() else "")
                between = bold.tail or ""
                bold.drop_tree()
                if re.search(r"\w", between):
                    break
            s.name = opening.sub("", _plain_hyphens(flat(name)), count=1).strip(" .[]\u00a7")
            if _gone(s.name) or s.name.endswith("REPEALED"):
                s.void = True
                return
            body = lines_of(el) or [""]
            body[0] = opening.sub("", body[0], count=1).lstrip("\u00a7 ")
            if not s.name and (m := re.match(r"([A-Z][^.]{3,150})\.\s+", body[0])):  # a heading in plain type
                s.name, body[0] = m[1], body[0][m.end():]
        elif (el.get("class") or "").startswith("XNotes"):
            break
        else:
            body += lines_of(el)
    text = "\n".join(join_marks([line for line in body if line])).strip()
    s.text = re.sub(r"\s*\[(?:L|CC|PC|RL|am|HRS|Imp|Pt of)\b[^\[\]]*\]\W*$", "", text)


def _plain_hyphens(text: str) -> str:
    return re.sub(r"[\u2010-\u2013]", "-", text)


# --- Idaho

def idaho(shelf: Shelf) -> Iterator[Section]:
    index = "https://legislature.idaho.gov/statutesrules/idstat/"

    def rows(url: str, path: tuple[Level, ...]) -> Iterator[Section]:
        if not (file := shelf.get(url)):
            return
        page = tree(file)
        for part, words in _links(page, rf"/{url.rstrip('/').rpartition('/')[2]}[A-Z]\w+/?$", url):  # a chapter in parts, articles or schedules
            yield from rows(part, (*path, Level("part", words.strip(" .").rpartition(" ")[2], "")))
        for row in page.xpath("//tr[.//a[contains(@href, '/SECT')]]"):
            cells = [flat(td.text_content()) for td in row.xpath("./td")]
            yield Section(cells[0], cells[-1].strip(" ."), urljoin(url, row.xpath(".//a/@href")[0]), path)

    for title_url, title in _links(tree(shelf.fetch(index)), r"/idstat/Title\w+/?$", index):
        if page := shelf.get(title_url):
            for url, chapter in _links(tree(page), r"/T\w+CH\w+/?$", title_url):
                yield from rows(url, (Level("title", re.sub(r"\D*", "", title, count=1), ""), Level("chapter", re.sub(r"^\D*", "", chapter), "")))


def idaho_section(shelf: Shelf, s: Section) -> None:
    if not (page := shelf.get(s.url)):
        return
    body: list[str] = []
    for div in tree(page).xpath("//div[@class='pgbrk']//div"):
        words = flat(div.text_content())
        if words.startswith("History:"):
            break
        if not body and not words.startswith(s.number + "."):
            continue
        if not body:
            for name in div.xpath(".//span[contains(@style, 'uppercase')]"):
                s.name = flat(name.text_content()).strip(" .") or s.name
                name.drop_tree()
            words = flat(div.text_content()).removeprefix(s.number + ".").strip()
        if words:
            body.append(words)
    s.text = "\n".join(join_marks(body))


# --- Rhode Island

def rhode_island(shelf: Shelf) -> Iterator[Section]:
    index = "https://webserver.rilegislature.gov/Statutes/"

    def chapter(url: str, path: tuple[Level, ...]) -> Iterator[Section]:
        if not (page := shelf.get(url)):
            return
        for to, words in _links(tree(page), r"\.html?$", url):
            words = words.replace("\u00a7", "").strip()
            if to.lower().endswith("/index.htm"):  # a part of the chapter
                yield from chapter(to, path)
            elif m := re.match(r"([\dA-Z][\w.-]*?)\.?\s+(.*)", words):
                yield Section(m[1], m[2].strip(" ."), to, path)

    for title_url, title in _links(tree(shelf.fetch(index)), r"(?i)TITLE[\w.]+/INDEX\.HTM$", index):
        if not (page := shelf.get(title_url)):
            continue
        t = re.search(r"TITLE([\w.]+)/", title_url)[1]
        for url, words in _links(tree(page), r"(?i)/INDEX\.HTM$", title_url):
            m = re.match(r"Chapter\s+([\w.-]+)\s*(.*)", words)
            if m:
                yield from chapter(url, (Level("title", t, title), Level("chapter", m[1].removeprefix(t + "-"), m[2])))


def rhode_island_section(shelf: Shelf, s: Section) -> None:
    if not (page := shelf.get(s.url)):
        return
    lines = lines_of(tree(page).xpath("//body")[0])
    start = next((i for i, x in enumerate(lines) if re.match(rf"§+\s*{re.escape(s.number)}\.", x.replace("&nbsp;", " "))), None)
    if start is None:
        return
    body = []
    for line in lines[start + 1 :]:
        if re.match(r"History of Section", line):
            break
        body.append(flat(line.replace("&nbsp;", " ")))
    s.text = "\n".join(join_marks(body))


# --- South Dakota

def south_dakota(shelf: Shelf) -> Iterator[Section]:
    api = "https://sdlegislature.gov/api/Statutes/"
    load = lambda url: json.loads(shelf.fetch(url).read_text("utf-8-sig"))  # noqa: E731
    for title in load(api + "Title"):
        t = title["Statute"]
        page = load(f"{api}Statute/{t}")["Html"]
        chapters = dict.fromkeys(re.findall(rf"Statute={re.escape(t)}-(\w+(?:\.\w+)?)[\"-]", page))  # some are named only by their sections
        for c in chapters:
            if not (file := shelf.get(f"{api}Statute/{t}-{c}")):
                continue
            chapter = json.loads(file.read_text("utf-8-sig"))
            path = (Level("title", t, tidy_name(title["CatchLine"] or "")), Level("chapter", f"{t}-{c}", tidy_name(chapter["CatchLine"] or "")))
            seen = set()
            # Each section opens a line with a link to itself: "15-6-6(a) Computation of time".
            for p in html.fromstring(chapter["Html"]).xpath("//p[a]"):
                number = flat(p.xpath("string(a[1])")).rstrip(".")
                words = flat(p.text_content())
                if number in seen or not number.startswith(f"{t}-{c}-") or not words.startswith(number):
                    continue
                seen.add(number)
                yield Section(number, words[len(number) :].strip(" .,"), f"https://sdlegislature.gov/Statutes/{number}", path)


def south_dakota_section(shelf: Shelf, s: Section) -> None:
    if not (file := shelf.get(f"https://sdlegislature.gov/api/Statutes/Statute/{s.number}")):
        return
    page = json.loads(file.read_text("utf-8-sig"))
    s.name = flat(page["CatchLine"] or "").strip(" .")
    body = []
    for line in lines_of(html.fromstring(page["Html"]).xpath("//body")[0]):
        if line.startswith("Source:"):
            break
        body.append(line)
    number = rf"^{re.escape(s.number)}(?:(?:\s+(?:to|through|and)\s+|\s*,\s*)\d+[A-Z]*-[-\w.]*\w)*\W*\s"  # "2-6-31 to 2-6-34. Executed"
    s.name = re.sub(number, "", s.name + " ").strip(" .-")
    s.text = re.sub(number, "", "\n".join(join_marks(body)) + " ").strip(" -").removeprefix(s.name).lstrip(". \n")
    # A section the voters turned down or that has done its work, or a heading over the sections that follow.
    s.void = not s.text or bool(re.match(r"Rejected by|Executed|Temporary and|Unconstitutional", s.name))


# --- Nebraska

def nebraska(shelf: Shelf) -> Iterator[Section]:
    index = "https://nebraskalegislature.gov/laws/browse-statutes.php"
    for url, _ in _links(tree(shelf.fetch(index)), r"browse-chapters\.php\?chapter=\w+$", index):
        page = tree(shelf.fetch(url))
        chapter = url.rsplit("=", 1)[1]
        for row in page.xpath("//td[span/a[contains(@href, 'statutes.php?statute=')]]"):
            link = row.xpath(".//a/@href")[0]
            yield Section(link.rsplit("=", 1)[1], flat(row.xpath("string(span[2])")).rstrip("."), urljoin(url, link), (Level("chapter", chapter, ""),))


def nebraska_section(shelf: Shelf, s: Section) -> None:
    if not (page := shelf.get(s.url)):
        return
    if not (found := tree(page).xpath("//div[@class='statute']")):
        return
    s.name = flat(" ".join(found[0].xpath("h3[1]//text()"))).rstrip(".") or s.name
    s.text = "\n".join(line for p in found[0].xpath("h3[1]/following-sibling::*[not(self::h2) and not(preceding-sibling::h2[2])]") for line in lines_of(p))
    s.void = not s.text and bool(re.match(r"Expiration of act|Act, expired|Note: This section was transferred", s.name))


# --- North Dakota

def north_dakota(shelf: Shelf) -> Iterator[Section]:
    index = "https://ndlegis.gov/general-information/north-dakota-century-code/index.html"
    seen = set()
    for row in tree(shelf.fetch(index)).xpath("//tr[td/a[contains(@href, '/cencode/')]]"):
        number = flat(row.xpath("string(td[1])"))
        chapter = number.rsplit("-", 1)[0]
        if number not in seen:  # a section in two versions is listed twice, and read once
            seen.add(number)
            name = flat(row.xpath("string(td[2])")).replace("\u2011", "-")
            yield Section(number, name, urljoin(index, row.xpath("td[1]//a/@href")[0]), (Level("title", chapter.partition("-")[0], ""), Level("chapter", chapter, "")))


def north_dakota_section(shelf: Shelf, s: Section) -> None:
    """One PDF holds a chapter. Its sections open "14-07.1-06. Penalty ...";
    one that is due to change stands there twice, "(Effective through ...)"
    and "(Effective after ...)", and we show both."""
    if not (pdf := shelf.get(s.url.partition("#")[0])):
        return
    page = layout(pdf)
    marks = list(re.finditer(rf"^\f?[ \t]*({re.escape(s.path[-1].num)}-\d+(?:\.\d+)*)\.[ \t]+(?=\S)", page, re.M))
    found = []
    for m, after in zip(marks, [*marks[1:], None]):
        if m[1] == s.number:
            head, *body = paragraphs(page[m.end() : after.start() if after else len(page)])
            name = re.match(r"((?:\([^)]*\)\s*)?.*?[^.\s]{2,}(?:\s*[-–]\s*Penalty)?)\.(?:\s+(.*))?$", head)
            found.append((name[1], [name[2] or "", *body]) if name else (head, body))
    if len(found) == 1:
        s.name = found[0][0]
        s.text = "\n".join(x for x in found[0][1] if x)
    elif found:
        found = [(name, [x for x in body if x]) for name, body in found]
        s.text = "\n".join(line for name, body in found for line in ([name + ".", *body] if body else []))


SITES: dict[str, Site] = {
    "HI": Site(hawaii, hawaii_section, "Hawaii Revised Statutes", "Hawaii State Legislature",
               "https://data.capitol.hawaii.gov/hrscurrent/", "HI:HRS:{}", "Haw. Rev. Stat. § {}", 22968),
    "ID": Site(idaho, idaho_section, "Idaho Statutes", "Idaho State Legislature",
               "https://legislature.idaho.gov/statutesrules/idstat/", "ID:IC:{}", "Idaho Code § {}", 22752),
    "KS": Site(kansas, kansas_section, "Kansas Statutes", "Kansas Legislature",
               "https://www.kslegislature.gov/b2025_26/laws/", "KS:KSA:{}", "K.S.A. {}", 29424, 0.7),
    "KY": Site(kentucky, kentucky_section, "Kentucky Revised Statutes", "Kentucky Legislative Research Commission",
               "https://apps.legislature.ky.gov/law/statutes/", "KY:KRS:{}", "KRS {}", 40462),
    "LA": Site(more.louisiana, more.louisiana_section, "Louisiana Laws", "Louisiana State Legislature",
               "https://legis.la.gov/legis/LawSearch.aspx", "", "", 52525),
    "ME": Site(more.maine, more.maine_section, "Maine Revised Statutes", "Maine Revisor of Statutes",
               "https://legislature.maine.gov/statutes/", "", "", 36002),
    "NE": Site(nebraska, nebraska_section, "Nebraska Revised Statutes", "Nebraska Legislature",
               "https://nebraskalegislature.gov/laws/browse-statutes.php", "NE:RS:{}", "Neb. Rev. Stat. § {}", 55677, 3.0),
    "ND": Site(north_dakota, north_dakota_section, "North Dakota Century Code", "North Dakota Legislative Council",
               "https://ndlegis.gov/general-information/north-dakota-century-code", "ND:NDCC:{}", "N.D. Cent. Code § {}", 29116),
    "NV": Site(nevada, None, "Nevada Revised Statutes", "Nevada Legislative Counsel Bureau",
               "https://www.leg.state.nv.us/nrs/", "NV:NRS:{}", "Nev. Rev. Stat. § {}", 47707),
    "OR": Site(more.oregon, None, "Oregon Revised Statutes", "Oregon Legislative Counsel",
               "https://www.oregonlegislature.gov/bills_laws/Pages/ORS.aspx", "OR:ORS:{}", "Or. Rev. Stat. § {}", 65625),
    "RI": Site(rhode_island, rhode_island_section, "Rhode Island General Laws", "Rhode Island General Assembly",
               "https://webserver.rilegislature.gov/Statutes/", "RI:RIGL:{}", "R.I. Gen. Laws § {}", 35254),
    "SD": Site(south_dakota, south_dakota_section, "South Dakota Codified Laws", "South Dakota Legislative Research Council",
               "https://sdlegislature.gov/Statutes", "SD:SDCL:{}", "S.D. Codified Laws § {}", 45884, headings=False),
    "UT": Site(more.utah, None, "Utah Code", "Utah State Legislature",
               "https://le.utah.gov/xcode/code.html", "UT:UC:{}", "Utah Code § {}", 27740),
    "VT": Site(more.vermont, None, "Vermont Statutes, appendices", "Vermont General Assembly",
               "https://legislature.vermont.gov/statutes/", "", "", 3011, 30.0),  # the pause that the site asks for
    "WY": Site(more.wyoming, None, "Wyoming Statutes", "Wyoming Legislative Service Office",
               "https://wyoleg.gov/stateStatutes/StatutesDownload", "WY:WS:{}", "Wyo. Stat. § {}", 20521),
}


class Supplement:
    """What one state's site has and `held` does not. `held` maps the
    identifiers we have, in lower case, to where they sit in the code."""

    def __init__(self, root: Path, code: str, held: dict[str, tuple[Level, ...]]) -> None:
        self.site = site = SITES[code]
        newest = 0.0

        def get(url: str) -> Path:
            nonlocal newest
            file = root / sha1(url.encode()).hexdigest()[:16]
            if not file.exists():
                fetch(url, file)
                time.sleep(site.pause)
            newest = max(newest, file.stat().st_mtime)
            return file

        self.shelf = Shelf(get)
        self._unread: list[Section] = []
        self.missing: list[str] = []  # listed, but with no text we could read
        # The new sections, under the identifier of the held section they follow.
        self.after: dict[str | None, list[Section]] = {}
        listed, previous, waiting = 0, None, []
        for s in site.sections(self.shelf):
            listed += 1
            s.identifier = s.identifier or site.identifier.format(s.number)
            s.citation = s.citation or site.cite.format(s.number)
            key = s.identifier.lower()
            if key in held:
                # The first sections of a chapter sit where the next one we hold does.
                for w in waiting:
                    if w.path[0].key == s.path[0].key:
                        w.path = held[key]
                previous, waiting = key, []
                last_top = s.path[0].key
                continue
            if _gone(s.name) or s.text is not None and (not s.text or GONE.match(s.text)):
                continue
            if site.read:
                site.read(self.shelf, s)
            if s.void:
                continue
            if not s.text:
                self.missing.append(s.number)
                self._unread.append(s)
            elif not _gone(s.name) and not (GONE.match(s.text) and len(s.text) < 300):
                if previous and last_top == s.path[0].key:
                    s.path = held[previous]
                else:
                    waiting.append(s)
                self.after.setdefault(previous, []).append(s)
        if listed < site.listed * 0.95:
            raise ValueError(f"{code} statutes: the state lists {listed} sections, not about {site.listed}. The site's layout may have changed.")
        self.source = Source(
            id=f"{code.lower()}-statutes-official",
            name=site.name,
            publisher=site.publisher,
            is_official=True,
            url=site.url,
            license="Public domain (law is not subject to copyright)",
            attribution=None,
            retrieved_on=date.fromtimestamp(newest) if newest else date.today(),
            currency_note="Read from the state's own site, for sections that our main source leaves out.",
        )
        pages = {s.url for s in self._unread}
        self.missing += [url for url in self.shelf.unread if url not in pages]
        self.found = sum(map(len, self.after.values()))
        self._seen: dict[str, list[str]] = {}

    def records(self, previous: str | None) -> Iterator[LawRecord]:
        for s in self.after.pop(previous, ()):
            if self._seen.setdefault(s.identifier, []).count(s.text):
                continue  # the same words twice
            self._seen[s.identifier].append(s.text)
            n = len(self._seen[s.identifier])
            again = f" [{n}]" if n > 1 else ""  # printed as it is and as it will be
            yield LawRecord(
                identifier=s.identifier + again,
                citation=s.citation + again,
                section_number=s.number,
                heading=self.site.headings and s.name or None,
                text=s.text,
                path=s.path,
                source_url=s.url,
                raw_format="official_text",
                source_id=self.source.id,
            )
