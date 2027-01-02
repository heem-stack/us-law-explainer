"""State regulations (administrative codes), each from the state's own site.

Every state publishes in its own way, so each has a reader: a function that
follows the state's list of chapters and yields its rules. `BOOKS` says which
states have one. A reader also reports what the state lists, so that a rule we
did not find is counted as missing instead of never being noticed."""

from __future__ import annotations

import json
import re
import time
from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import date
from hashlib import sha1
from pathlib import Path
from urllib.parse import quote, urljoin

from lxml import html

from law_engine.coverage import catalog
from law_engine.fetch import fetch
from law_engine.model import Jurisdiction, LawRecord, Level, Release, Source
from law_engine.sources import big_state_regulations as big
from law_engine.sources import more_state_regulations as more
from law_engine.sources import regulation_sites as sites
from law_engine.sources.constitution_text import html_lines
from law_engine.sources.regulation_text import (
    GONE,
    Rule,
    Shelf,
    flat,
    join_marks,
    layout,
    lines_of,
    numbered,
    paragraphs,
    tidy_name,
    tree,
    word_paragraphs,
)


def virginia(shelf: Shelf) -> Iterator[Rule]:
    site = "https://law.lis.virginia.gov"
    data = lambda path: json.loads(shelf.fetch(f"{site}/api/{path}/").read_text("utf-8-sig"))  # noqa: E731
    for title in data("AdministrativeCodeGetTitleListOfJson"):
        t = title["TitleNumber"]
        for agency in data(f"AdministrativeCodeGetAgencyListOfJson/{t}")["AgencyList"]:
            a = agency["AgencyNumber"]
            for chapter in data(f"AdministrativeCodeChapterListOfJson/{t}/{a}")["AgencyList"][0]["ChapterList"] or []:
                c = chapter["ChapterNumber"]
                if c == "Preface" or "[Repealed]" in chapter["ChapterName"]:
                    continue
                url = f"{site}/admincodefull/title{t}/agency{a}/chapter{c}/"
                if not (page := shelf.get(url)):
                    continue
                path = (Level("title", t, title["TitleName"]), Level("agency", a, agency["AgencyName"]), Level("chapter", c, chapter["ChapterName"]))
                yield from virginia_chapter(shelf, page.read_text("utf-8"), path, f"{site}/admincode/title{t}/agency{a}/chapter{c}")


def virginia_chapter(shelf: Shelf, page: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    # Cut before parsing: a tag left open in one rule would swallow the next ones.
    article = page.split("id='admincode'", 1)[-1].split("</article>")[0]
    for part in re.split(r"<p class=[\"']?vacno[\"']?>", article)[1:]:
        title, _, body = part.partition("</p>")
        # Lists of forms and of documents that a chapter refers to have no number.
        if not (m := re.match(r"(\d+VAC[\w.:-]+?)\.?\s+(.*)", flat(html.fromstring(f"<i>{title}</i>").text_content()))):
            continue
        number, heading = m[1], m[2].rstrip(". ")
        lines = join_marks(html_lines(f"<div>{body}</div>".encode(), "/*", "//*[@class='auth' or @class='history' or self::h1 or self::h2 or self::h3]"))
        if lines and lines[0].startswith(number + "."):  # some say their number and heading twice
            lines[0] = re.sub(rf"^{re.escape(number)}\.\s*(?:{re.escape(heading)})?[.\s]*", "", lines[0])
        text = "\n".join(line for line in lines if line)
        if GONE.match(heading) or not text:
            shelf.gone.add(number)
        else:
            yield Rule(number, heading, text, path, f"{url}/section{number.split('-', 2)[2]}/")


def nevada(shelf: Shelf) -> Iterator[Rule]:
    index = "https://www.leg.state.nv.us/nac/Chapters.html"
    for a in tree(shelf.fetch(index), "cp1252").xpath("//a[@href]"):
        if re.fullmatch(r"NAC-\w+\.html", a.get("href")) and (page := shelf.get(url := urljoin(index, a.get("href")))):
            names = a.xpath("ancestor::tr[1]/td[2]")
            chapter = Level("chapter", flat(a.text_content()).removeprefix("NAC-"), flat(names[0].text_content()) if names else "")
            yield from nevada_chapter(shelf, tree(page, "cp1252"), chapter, url)


def nevada_chapter(shelf: Shelf, page: html.HtmlElement, chapter: Level, url: str) -> Iterator[Rule]:
    clean = lambda s: re.sub(r"^NAC\s*", "", flat(s))  # noqa: E731
    for a in page.xpath("//p[starts-with(@class, 'MsoToc')]/a[contains(@href, 'Sec')] | //p[starts-with(@class, 'COLeadline')]/a[contains(@href, 'Sec')]"):
        if re.match(r"\d", number := clean(a.text_content())):  # and not a statute the chapter mentions
            shelf.listed.add(number)
    rule: Rule | None = None
    body: list[str] = []
    group: tuple[Level, ...] = ()

    def finish() -> Iterator[Rule]:
        if rule:
            rule.text = "\n".join(join_marks(body)).replace("Ê", "→")  # an arrow, in the font the state uses
            if GONE.match(rule.text) and len(rule.text) < 300 or not rule.text:
                shelf.gone.add(rule.number)
            else:
                yield rule

    for el in page.xpath("//body//*[self::p or self::table][not(ancestor::table)]"):
        kind = el.get("class") or ""
        if kind.startswith(("MsoToc", "COLeadline", "COHead")) or kind in ("NACSource", "NACReview", "Chapter"):
            continue
        if kind == "DocHeading":
            yield from finish()
            rule, body, group = None, [], (Level("part", "", tidy_name(flat(el.text_content()))),)
            continue
        numbers = el.xpath(".//span[@class='NACSection']")
        number = clean("".join(n.text_content() for n in numbers)).rstrip("“")
        if el.tag == "p" and re.match(r"\d", number):
            yield from finish()
            leads = el.xpath(".//span[@class='NACLead']")
            heading = re.sub(r"\s*\(NRS [^)]*\)$", "", flat("".join(x.text_content() for x in leads)))
            rule = Rule(number, heading.rstrip(".“ "), "", (chapter, *group), f"{url}#NAC{number.replace('.', 'Sec')}")
            opened = "“" if leads and leads[-1].text_content().rstrip().endswith("“") else ""  # belongs to the text
            for x in (*numbers, *leads, *el.xpath(".//span[@class='NRSAuthority']")):
                x.drop_tree()
            body = lines_of(el)
            if opened and body:
                body[0] = opened + body[0]
        elif rule:
            body += lines_of(el)
    yield from finish()


def south_dakota(shelf: Shelf) -> Iterator[Rule]:
    api = "https://sdlegislature.gov/api/Rules"
    for article in json.loads(shelf.fetch(api).read_text("utf-8-sig")):
        if article["Status"] == "Active" and (page := shelf.get(f"{api}/{article['RuleNumber']}")):
            yield from south_dakota_article(shelf, json.loads(page.read_text("utf-8-sig"))["Html"])
    shelf.listed -= _SD_MISPRINTS


# Numbers printed wrong in the lists; the rules themselves are there under the right ones.
_SD_MISPRINTS = {"20:06:27:30", "20:70:02:12", "20:70:02:13", "20:80:19:09", "44:77:03:09", "47:43:04:12.01", "67:13:36:03"}


_SD_RULE = r"0*(\d+(?::\d+[A-Za-z]?(?:\.\d+)*){3}(?:\.\d+)*)"


def south_dakota_article(shelf: Shelf, page: str) -> Iterator[Rule]:
    names: dict[str, str] = {}
    for doc in re.split(r"<hr\s*/?>", page):
        body = re.search(r"<body[^>]*>(.*?)(?:</body>|$)", doc, re.S)
        lines = html_lines(f"<div>{body[1] if body else ''}</div>".encode(), "/*")
        if not lines:
            continue
        lines[0] = re.sub(r"^(\d+);(?=\d+:)", r"\1:", lines[0])
        if above := re.match(r"\W*(?:ARTICLES?|CHAPTER)\s+0*([\d:.A-Za-z]+)|Section$", lines[0], re.I):
            end = next((i for i, line in enumerate(lines) if re.match(r"(Chapter|Section)\b|0*\d+:\d+", line)), len(lines))
            if above[1]:
                names[above[1]] = tidy_name(" ".join(lines[1:end]).split(" (Repealed")[0])
            for line in lines[end:]:
                if m := re.match(_SD_RULE + r"(?:,? (?:and|to|through) \S+)?\.?\s+(.*)", line):
                    (shelf.gone if GONE.match(m[2]) else shelf.listed).add(m[1])
            continue
        title = re.search(r"<title>\s*(?:Rule)?\s*(.*?)\s*</title>", doc, re.S)
        number, _, name = flat(html.fromstring(f"<i>{title[1]}</i>").text_content()).partition(" ") if title and title[1] else ("", "", "")
        number, name = re.sub(r"^0+(?=\d)", "", number), name.strip(" .")
        if appendix := re.search(r"^Chapter 0*([\d:.]+)\n(?:.*\n)??(APPENDIX.*)$", "\n".join(lines[:9]), re.M | re.I):
            at = lines.index(appendix[2])
            number, name = f"{appendix[1]} {appendix[2].title()}", name or tidy_name(" ".join(lines[1 : at - 1]))
            lines = [line for line in lines[at + 1 :] if not re.match(r"SEE:|Source:|LRC Editor|General Authority:|Law Implemented:|\W*$", line)]
        end = next((i for i, line in enumerate(lines) if re.match(r"(Source|General Authority|Authority|Law Implemented)\s*:", line)), len(lines))
        text = "\n".join(join_marks(lines[:end]))
        if not appendix and (opens := re.match(rf"\W*{_SD_RULE}(?:\s*(?:,|to|through|and)\s*{_SD_RULE})*\s*\.?\s*", text)):  # the rule opens with its number and heading
            text = text[opens.end() :]
            if number not in shelf.listed or opens[1] in shelf.listed:  # else the rule misprints its own number
                number = opens[1]
        elif not number:
            if "(Repealed)" not in " ".join(lines)[:200]:
                shelf.unread.append(" ".join(lines)[:80])
            continue
        # Without a title of its own, the heading is the first sentence.
        head = re.compile(re.escape(name).replace(r"\ ", r"\s+").replace(r"\-", r"\W+") + r"\s*\.?\s*" if name else r"(.{3,300}?)\.(?:\s+|$|(?-i:(?=[A-Z][a-z])))", re.I)
        if m := head.match(text):
            name, text = name or m[1], text[m.end() :]
        if not text or GONE.match(name) or re.match("Amended and Renamed", name, re.I) or GONE.match(text) and len(text) < 200 or re.search(r"^.{0,40}\b(Repealed|Void)\.?$", text):
            shelf.gone.add(number)
            continue
        parts = number.split(" ")[0].split(":")
        path = tuple(Level(kind, n, names.get(n, "")) for kind, n in (("article", ":".join(parts[:2])), ("chapter", ":".join(parts[:3]))) if n in names or n.count(":") < 3)
        yield Rule(number, name, text, path, f"https://sdlegislature.gov/Rules/Administrative/{':'.join(parts)}")


def minnesota(shelf: Shelf) -> Iterator[Rule]:
    index = "https://www.revisor.mn.gov/rules/numerical/"
    for row in tree(shelf.fetch(index)).xpath("//tr[td/a]"):
        number, name, agency = (flat(td.text_content()) for td in row.xpath("td")[:3])
        if re.fullmatch(r"\d+", number) and (page := shelf.get(f"https://www.revisor.mn.gov/rules/{number}/full")):
            yield from minnesota_chapter(shelf, tree(page), (Level("agency", "", agency), Level("chapter", number, tidy_name(name))))


def minnesota_chapter(shelf: Shelf, page: html.HtmlElement, path: tuple[Level, ...]) -> Iterator[Rule]:
    for row in page.xpath("//tr[td/a[starts-with(@href, '#rule.')]]"):
        number, name = (flat(td.text_content()) for td in row.xpath("td")[:2])
        (shelf.gone if GONE.match(name) else shelf.listed).add(number)
    for part in page.xpath("//div[starts-with(@id, 'rule.')][contains(concat(' ', @class, ' '), ' part ')]"):
        number = part.get("id").removeprefix("rule.")
        for el in part.xpath(".//a[contains(@class, 'permalink')]"):
            el.drop_tree()
        heading, gone = "", False
        for head in part.xpath("./h1"):
            heading, gone = flat(head.text_content()).removeprefix(number).strip(" ."), "repealed" in head.get("class")
            head.drop_tree()
        for no in part.xpath(".//*[contains(@class, 'subp_no')]"):  # "Subp. 2." and its heading are one line
            no.tag = "span"
            no.tail = " "
            if (after := no.getnext()) is not None and "headnote" in (after.get("class") or ""):
                after.tag = "span"
                after.tail = " " + (after.tail or "").strip()
                if (words := after.getnext()) is not None and words.tag == "p":
                    words.tag = "span"
        text = "\n".join(lines_of(part))
        if not text or gone or GONE.match(text) and len(text) < 300:
            shelf.gone.add(number)
            continue
        yield Rule(number, tidy_name(heading), text, path, f"https://www.revisor.mn.gov/rules/{number}/")


def kentucky(shelf: Shelf) -> Iterator[Rule]:
    site = "https://apps.legislature.ky.gov/law/kar/titles"

    def entries(url: str) -> Iterator[tuple[str, str, str, bool]]:
        for a in tree(shelf.fetch(url)).xpath("//nav[@class='kar-nav-list']//a"):
            name = flat("".join(a.xpath(".//*[@class='kar-name']")[0].itertext()))
            status = flat("".join(a.xpath(".//*[starts-with(@class, 'kar-status')]/text()")))
            # Others are out of force: "Recodified", "EmergencySuperseded", "Expired". Titles and chapters have none.
            if not status or status.endswith("Current"):
                # titles/016/002/010/, or titles/016/002/010/352/ beside a proposed version
                parts = a.get("href").rpartition("titles/")[2].strip("/").split("/")
                yield parts[min(2, len(parts) - 1)], name, urljoin(url, a.get("href")), status.startswith("Emergency")

    for t, title, *_ in entries(f"{site}.htm"):
        for c, chapter, *_ in entries(f"{site}/{t}/"):
            path = (Level("title", t.lstrip("0"), title), Level("chapter", c.lstrip("0"), chapter))
            # An emergency regulation in force stands in for the ordinary one beside it.
            rules = {}
            for r, name, url, _ in sorted(entries(f"{site}/{t}/{c}/"), key=lambda e: e[3]):
                rules[r] = name, url
            for r, (name, url) in rules.items():
                number = f"{t.lstrip('0')} KAR {c.lstrip('0')}:{r}"
                shelf.listed.add(number)
                if page := shelf.get(url):
                    yield from kentucky_rule(shelf, tree(page), number, name, path, url)


def kentucky_rule(shelf: Shelf, page: html.HtmlElement, number: str, name: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    found = page.xpath("(//*[@id='regular-content']//div[@class='regulation-content'])[1]")
    if not found:
        return
    body = found[0]
    for old in body.xpath(".//del | .//*[@data-removed]"):  # words an amendment took out
        if old.getparent() is not None:
            old.drop_tree()
    out = []
    for item in body.xpath(".//*[@data-metadata-item-type='necessity-function-conformity']/*[@class='metadata-item-text']"):
        out += ["Necessity, function, and conformity: " + flat(item.text_content())]
    for el in body.xpath("./*[not(self::h1) and not(@class='metadata')]"):
        for head in el.xpath(".//*[@class='headers']"):
            head.tag, head.tail = "span", " " + (head.tail or "")
        out += lines_of(el)
    if all(re.search(r"(^|[:.] )Not available$", line) for line in out):  # an emergency rule that has run out
        shelf.gone.add(number)
    else:
        yield Rule(number, name, "\n".join(join_marks(out)), path, url)


def north_dakota(shelf: Shelf) -> Iterator[Rule]:
    index = "https://www.ndlegis.gov/agency-rules/north-dakota-administrative-code"
    for a in tree(shelf.fetch(index)).xpath("//table//a[contains(@href, 'acdata/pdf/')]"):
        number, name = flat(a.text_content()), flat("".join(a.xpath("ancestor::tr[1]/td[2]//text()")))
        if GONE.search(name[-14:]) or not (page := shelf.get(url := urljoin(index, a.get("href")))):
            continue
        path = []
        for level in reversed(a.xpath("ancestor::details/summary")):
            if m := re.match(r"(Title|Article) ([\d.-]+) - (.*)", flat(level.text_content())):
                path.insert(0, Level(m[1].lower(), m[2], m[3]))
        yield from north_dakota_chapter(shelf, layout(page), (*path, Level("chapter", number, name)), url)


_ND_RULE = r"(\d+(?:\.\d+)*(?:-\d+(?:\.\d+)*){3})"


def north_dakota_chapter(shelf: Shelf, page: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    chapter = path[-1].num
    # A line that begins with a number after "section" cites that rule and does not start it.
    cited = "".join(f"(?<!{word})" for word in ("section", "sections", "and", "or", "through", ","))
    for number, text in numbered(page, re.compile(rf"(?:(?:\n[ \t]*\n|{cited}\n\f|\A)[ \t]*|{cited}\n[ \t]*(?=\S+ +\S.*\n[ \t]*\n)){_ND_RULE}\.\s+(?=\S)"), lambda n: n.startswith(chapter + "-")):
        heading, body = paragraphs(text)[0], paragraphs(text)[1:]
        end = next((i for i, p in enumerate(body) if re.match(r"(History|General Authority|Law Implemented)\s*:", p)), len(body))
        body = body[:end]
        if not body or GONE.match(heading) or GONE.match(body[0]) and len(body[0]) < 200:
            shelf.gone.add(number)
        else:
            yield Rule(number, heading.rstrip("."), "\n".join(body), path, url)
    contents = page.split("Section", 1)[-1]
    for m in re.finditer(rf"^\s*{_ND_RULE}\s+(?=[^\s.])(.*(?:\n {{12,}}\S.*)*)$", contents, re.M):
        if m[1].startswith(chapter + "-"):
            (shelf.gone if GONE.search(m[2]) and "[" in m[2] else shelf.listed).add(m[1])


def iowa(shelf: Shelf) -> Iterator[Rule]:
    index = "https://www.legis.iowa.gov/law/administrativeRules/agencies"
    for row in tree(shelf.fetch(index)).xpath("//tr[td/a[contains(@href, 'chapters?agency')]]"):
        cells = row.xpath("td")
        m = re.match(r"(.*?)\s*\[(\w+)\]", flat(cells[0].text_content()))
        agency = Level("agency", m[2], m[1])
        link = urljoin(index, row.xpath("td/a[contains(@href, 'chapters?agency')]/@href")[0])
        for chapter in tree(shelf.fetch(link)).xpath("//tr[td/a[contains(@href, '.rtf')]]"):
            named = re.match(r"Chapter (\w+)\s*(.*)", flat(chapter.xpath("td")[0].text_content()))
            url = urljoin(index, chapter.xpath("td/a[contains(@href, '.rtf')]/@href")[0])
            if named and not GONE.match(named[2]) and (page := shelf.get(url)):
                yield from iowa_chapter(shelf, word_paragraphs(page), (agency, Level("chapter", named[1], tidy_name(named[2]))), url.replace(".rtf", ".pdf"))


def iowa_chapter(shelf: Shelf, page: list[tuple[str, str]], path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    start = re.compile(rf"\d?{path[0].num}\s*—\s*({path[1].num}\.\d+(?:\.\d+)?)\s*(?:\(([^)]*)\))?\s*")
    rule: Rule | None = None
    body: list[str] = []

    def finish() -> Iterator[Rule]:
        if rule and (not body or GONE.match(rule.heading) or GONE.match(body[0]) and len(body[0]) < (400 if len(body) == 1 else 120)):
            shelf.gone.add(rule.number)
        elif rule:
            rule.text = "\n".join(body)
            yield rule

    group: tuple[Level, ...] = ()
    for bold, words in page:
        if (m := start.match(words)) and not (rule and rule.number == f"{path[0].num}-{m[1]}"):  # a rule's form repeats its number
            yield from finish()
            heading = bold[m.end() :].strip() if start.match(bold) else ""
            rest = words[m.end() :].removeprefix(heading).strip()
            rule, body = Rule(f"{path[0].num}-{m[1]}", heading.strip(" ."), "", (*path, *group), url), [rest] if rest else []
        elif re.match(r"\[(ARC|Filed|Editorial|Prior to|Objection|Effective date)|(These rules are|This rule is|This chapter is|The rules in this) .{0,40}intended to implement|\[.*\d+/\d+/\d+.*\]$", words):
            continue
        elif re.fullmatch(r"DIVISION [IVXLC]+[A-Z]?|PART [A-Z\d]+", words):
            yield from finish()
            rule, body, group = None, [], (Level(words.split()[0].lower(), words.split()[1], ""),)
        elif rule and not re.fullmatch(r"(Rules? .* reserved\.?)", words, re.I):
            body.append(words)
        elif group and not group[0].name and words.isupper():
            group = (Level(group[0].kind, group[0].num, tidy_name(words)),)
    yield from finish()


def south_carolina(shelf: Shelf) -> Iterator[Rule]:
    index = "https://www.scstatehouse.gov/coderegs/statmast.php"
    for row in tree(shelf.fetch(index)).xpath("//tr[td/a]"):
        if not (m := re.match(r"CHAPTER (\d+)\s*[-–—]*\s*(.*)", flat(row.xpath("td")[0].text_content()))):
            continue
        links = [urljoin(index, a) for a in row.xpath("td/a/@href")]
        for link in [x for x in links if re.search(r"Chapter\d+\.php$", x)]:  # a chapter in several files
            links += [urljoin(link, a) for a in tree(shelf.fetch(link)).xpath("//a/@href")]
        text = ""
        first = ""
        for url in dict.fromkeys(quote(x, safe=":/()%") for x in links if re.search(r"(?i)coderegs/.*\.pdf$", x)):
            if page := shelf.get(url):
                first = first or url
                text += "\n\f" + layout(page)
        yield from south_carolina_chapter(shelf, text, Level("chapter", m[1], tidy_name(re.sub(r"\s*-+\s*", ": ", m[2]))), first)


def south_carolina_chapter(shelf: Shelf, page: str, chapter: Level, url: str) -> Iterator[Rule]:
    number = rf"({chapter.num}[–-]\d+[A-Z]?(?:\.\d+[A-Z]?)*(?:[–-]\d+)?)\."
    for contents in re.findall(r"^\f?REG\.\n((?:.*\S.*\n)+)", page, re.M):
        shelf.listed.update(n.replace("–", "-") for n in re.findall(rf"^\f?{number}\s+\S", contents, re.M))
    start = re.compile(
        rf"^(?<=\n\n){number}(?: {{3,}}|\s*\n\s+)(?=\S)|^\f?{number} {{5,}}(?=\S)"
        rf"|^(?:(?<=\n\n)|\f)[ \t]*{number[:-2]}\.?\s+(?=[A-Z][^a-z\n]{{8,}}$)", re.M)  # centered, in capitals
    for number, text in numbered(_SC_NOTES.sub("\n", page), start, lambda n: True):
        number = number.replace("–", "-")
        lines = re.sub(r"\s*\(Statutory Authority(?:[^()]|\([^()]*\))*\)", "", text).split("\n")
        cut = next((i for i, line in enumerate(lines) if i and not re.match(r" {10,}\S", line)), len(lines))
        heading = tidy_name(re.split(r"\s+Table of Contents\b", flat(" ".join(lines[:cut])), flags=re.I)[0])
        body = paragraphs("\n".join(lines[cut:]), indented=True)
        if body and re.match(r"REG\.|\d+[–-]\d[\d.]*\. ", body[0]):
            continue  # an entry of the table of contents, at the top of a page
        if not body or GONE.match(heading) or GONE.match(body[0]) and len(body[0]) < 200:
            shelf.gone.add(number)
        else:
            yield Rule(number, heading, "\n".join(body), (chapter,), url)


# A rule's history and the editor's notes run to a blank line, over a page break if need be.
_SC_NOTES = re.compile(r"^\f?\s*(?:HISTORY:|Editor[’']s Notes?|Code Commissioner[’']s Note).*(?:(?<!\.)\n\f?(?!\s*$).*|\n(?!\s*$|\f).*)*", re.M)


@dataclass(frozen=True)
class Book:
    read: Callable[[Shelf], Iterator[Rule]]
    name: str
    publisher: str
    url: str  # the page a reader can check
    cite: str  # how one of its rules is cited
    rules: int  # how many we found when we last checked the result by hand
    pause: float = 1.0  # seconds between requests; more where the site asks for more
    note: str = ""  # what the state says about this copy
    title_form: str = "Title {}"
    official: bool = True
    headers: Mapping[str, str] = field(default_factory=dict)  # the form in which the site is asked


BOOKS: dict[str, Book] = {
    "IA": Book(iowa, "Iowa Administrative Code", "Iowa Legislative Services Agency",
               "https://www.legis.iowa.gov/law/administrativeRules/agencies", "Iowa Admin. Code r. {}", 16536),
    "KY": Book(kentucky, "Kentucky Administrative Regulations", "Kentucky Legislative Research Commission",
               "https://apps.legislature.ky.gov/law/kar/titles.htm", "{}", 4240, title_form="{} KAR"),
    "MN": Book(minnesota, "Minnesota Rules", "Minnesota Office of the Revisor of Statutes",
               "https://www.revisor.mn.gov/rules/", "Minn. R. {}", 15607),
    "NV": Book(nevada, "Nevada Administrative Code", "Nevada Legislative Counsel Bureau",
               "https://www.leg.state.nv.us/nac/", "Nev. Admin. Code § {}", 30752),
    "ND": Book(north_dakota, "North Dakota Administrative Code", "North Dakota Legislative Council",
               "https://www.ndlegis.gov/agency-rules/north-dakota-administrative-code", "N.D. Admin. Code § {}", 11494),
    "SC": Book(south_carolina, "South Carolina Code of State Regulations", "South Carolina Legislative Council",
               "https://www.scstatehouse.gov/coderegs/statmast.php", "S.C. Code Ann. Regs. {}", 5845, official=False,
               note="The state calls this online copy unofficial; the printed volumes are the official version."),
    "SD": Book(south_dakota, "Administrative Rules of South Dakota", "South Dakota Legislative Research Council",
               "https://sdlegislature.gov/Rules/Administrative", "S.D. Admin. R. {}", 19933),
    "VA": Book(virginia, "Virginia Administrative Code", "Virginia Code Commission",
               "https://law.lis.virginia.gov/admincode/", "{}", 21849, pause=10.0, title_form="{} VAC"),
    "AK": Book(more.alaska, "Alaska Administrative Code", "Alaska Legislature",
               "https://www.akleg.gov/basis/aac.asp", "Alaska Admin. Code tit. {}", 17715),
    "LA": Book(more.louisiana, "Louisiana Administrative Code", "Louisiana Office of the State Register",
               "https://www.doa.la.gov/doa/osr/louisiana-administrative-code/", "La. Admin. Code tit. {}", 26210),
    "MO": Book(more.missouri, "Missouri Code of State Regulations", "Missouri Secretary of State",
               "https://www.sos.mo.gov/adrules/csr/csr.asp", "{}", 5862),
    "RI": Book(more.rhode_island, "Rhode Island Code of Regulations", "Rhode Island Department of State",
               "https://rules.sos.ri.gov/organizations", "{}", 11440),
    "WA": Book(more.washington, "Washington Administrative Code", "Washington State Code Reviser",
               "https://app.leg.wa.gov/wac/", "Wash. Admin. Code § {}", 51263),
    "WV": Book(sites.west_virginia, "West Virginia Code of State Rules", "West Virginia Secretary of State",
               "https://apps.sos.wv.gov/adlaw/csr/", "W. Va. Code R. § {}", 14303),
    "AR": Book(sites.arkansas, "Code of Arkansas Rules", "Arkansas Bureau of Legislative Research",
               "https://codeofarrules.arkansas.gov/Rules/Search", "{}", 21654),
    "DE": Book(sites.delaware, "Delaware Administrative Code", "Delaware Registrar of Regulations",
               "https://regulations.delaware.gov/AdminCode", "{}", 9005),
    "FL": Book(sites.florida, "Florida Administrative Code", "Florida Department of State",
               "https://www.flrules.org/gateway/Browse.asp", "Fla. Admin. Code R. {}", 16447),
    "ID": Book(sites.idaho, "Idaho Administrative Code", "Idaho Division of Financial Management",
               "https://adminrules.idaho.gov/current-rules/", "Idaho Admin. Code r. {}", 8743),
    "IN": Book(sites.indiana, "Indiana Administrative Code", "Indiana Legislative Services Agency",
               "https://iar.iga.in.gov/code/current", "{}", 25917),
    "KS": Book(sites.kansas, "Kansas Administrative Regulations", "Kansas Secretary of State",
               "https://rules.ks.gov/", "Kan. Admin. Regs. § {}", 9535, title_form="Agency {}"),
    "MI": Book(sites.michigan, "Michigan Administrative Code", "Michigan Office of Administrative Hearings and Rules",
               "https://ars.apps.lara.state.mi.us/AdminCode/AdminCode", "Mich. Admin. Code R {}", 16248),
    "MT": Book(sites.montana, "Administrative Rules of Montana", "Montana Secretary of State",
               "https://rules.mt.gov/", "Mont. Admin. R. {}", 13813),
    "NE": Book(sites.nebraska, "Nebraska Administrative Code", "Nebraska Secretary of State",
               "https://rules.nebraska.gov/", "{}", 12824),
    "UT": Book(sites.utah, "Utah Administrative Code", "Utah Office of Administrative Rules",
               "https://adminrules.utah.gov/public/home", "Utah Admin. Code r. {}", 19384),
    # The counts of Illinois and Texas are careful estimates from a sample, until their first full load.
    "IL": Book(big.illinois, "Illinois Administrative Code", "Illinois Joint Committee on Administrative Rules",
               "https://www.ilga.gov/agencies/JCAR/AdminCode", "{}", 45000, pause=10.0, official=False,
               note="The state calls this online copy unofficial; the Secretary of State holds the official one."),
    "NM": Book(big.new_mexico, "New Mexico Administrative Code", "New Mexico Commission of Public Records",
               "https://www.srca.nm.gov/nmac-home/nmac-titles/", "{} NMAC", 42835),
    "TX": Book(big.texas, "Texas Administrative Code", "Texas Secretary of State",
               "https://texas-sos.appianportalsgov.com/rules-and-meetings?interface=VIEW_TAC", "{}", 20000, headers=big.TEXAS_HEADERS),
}


class StateRegulations:
    def __init__(self, root: Path, code: str) -> None:
        self.book = book = BOOKS[code]
        newest = 0.0

        def get(url: str, body: object = None) -> Path:
            nonlocal newest
            file = root / sha1((url if body is None else f"{url} {json.dumps(body)}").encode()).hexdigest()[:16]
            if not file.exists():
                fetch(url, file, body=body, headers=book.headers)
                time.sleep(book.pause)
            newest = max(newest, file.stat().st_mtime)
            return file

        self.shelf = shelf = Shelf(get)
        # A site can show one chapter in two places: keep one copy of the same words.
        self.found = list({(r.number, r.text): r for r in book.read(shelf)}.values())
        # Half the rules can go missing without an error when a site changes its layout.
        if len(self.found) < book.rules * 0.95:
            raise ValueError(f"{code} regulations: found {len(self.found)} rules, not about {book.rules}. The site's layout may have changed.")
        read = {r.number for r in self.found}
        self.missing = sorted(shelf.listed - read - shelf.gone) + shelf.unread
        self.skipped = Counter({"repealed or reserved": len(shelf.gone - read)})
        name = next(j["name"] for j in catalog() if j["code"] == code)
        self.release = Release(
            source=Source(
                id=f"{code.lower()}-regulations",
                name=book.name,
                publisher=book.publisher,
                is_official=book.official,
                url=book.url,
                license="Public domain (law is not subject to copyright)",
                attribution=None,
                retrieved_on=date.fromtimestamp(newest) if newest else date.today(),
                currency_note=" ".join(x for x in ("As the state's own site showed it on the day we read it.", book.note) if x),
            ),
            jurisdiction=Jurisdiction(code, name, "state"),
            corpus="regulations",
            scope="reg:",
            expected_sections=len(self.found) + len(self.missing),
            title_form=book.title_form,
        )

    def records(self) -> Iterator[LawRecord]:
        seen: Counter[str] = Counter()
        for r in self.found:
            seen[r.number] += 1
            again = f" [{seen[r.number]}]" if seen[r.number] > 1 else ""  # printed as it is and as it will be
            yield LawRecord(
                identifier=f"reg:{r.number}{again}",
                citation=self.book.cite.format(r.number) + again,
                section_number=r.number,
                heading=r.heading or None,
                text=r.text,
                path=(Level("code", "", self.book.name), *r.path),
                source_url=r.url,
                raw_format="official_text",
            )
