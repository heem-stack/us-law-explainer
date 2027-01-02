"""State constitutions, each from the state's own official site.

`SITES` says where each state publishes its constitution and how its headings
look; constitution_text.py does the splitting. A state that is not here either
refuses automated readers, asks them to stay away, or could not be reached;
catalog.json gives the reason for each, and /coverage shows it."""

from __future__ import annotations

import csv
import json
import re
import subprocess
import time
import zipfile
from collections import Counter
from collections.abc import Iterator
from datetime import date
from hashlib import sha1
from io import BufferedReader
from pathlib import Path
from urllib.parse import urljoin

from lxml import etree, html

from law_engine.coverage import catalog
from law_engine.fetch import RemoteFile, fetch
from law_engine.model import Jurisdiction, LawRecord, Level, Release, Source
from law_engine.sources.constitution_text import (
    NUMBER,
    Get,
    Page,
    Section,
    Site,
    html_lines,
    linked,
    many,
    one_html,
    one_pdf,
    one_rtf,
    pdf_lines,
    split,
)

_ABBREVIATIONS = dict(
    pair.split("=")
    for pair in (
        "AL=Ala.|AK=Alaska|AZ=Ariz.|AR=Ark.|CA=Cal.|CO=Colo.|CT=Conn.|DE=Del.|FL=Fla.|GA=Ga.|HI=Haw.|ID=Idaho|IL=Ill.|"
        "IN=Ind.|IA=Iowa|KS=Kan.|KY=Ky.|LA=La.|ME=Me.|MD=Md.|MA=Mass.|MI=Mich.|MN=Minn.|MS=Miss.|MO=Mo.|MT=Mont.|NE=Neb.|"
        "NV=Nev.|NH=N.H.|NJ=N.J.|NM=N.M.|NY=N.Y.|NC=N.C.|ND=N.D.|OH=Ohio|OK=Okla.|OR=Or.|PA=Pa.|RI=R.I.|SC=S.C.|SD=S.D.|"
        "TN=Tenn.|TX=Tex.|UT=Utah|VT=Vt.|VA=Va.|WA=Wash.|WV=W. Va.|WI=Wis.|WY=Wyo."
    ).split("|")
)


class StateConstitution:
    def __init__(self, root: Path, code: str) -> None:
        self.site = site = SITES[code]
        self.abbreviation = _ABBREVIATIONS[code]
        newest = 0.0

        def get(url: str) -> Path:
            nonlocal newest
            file = root / sha1(url.encode()).hexdigest()[:16]
            if not file.exists():
                fetch(url, file)
                time.sleep(site.pause)
            newest = max(newest, file.stat().st_mtime)
            return file

        self.found = split(site, site.load(get))
        # Half the sections can go missing without an error when a site changes its layout.
        if len(self.found) < site.sections * 0.97:
            raise ValueError(f"{code} constitution: found {len(self.found)} sections, not about {site.sections}. Its page layout may have changed.")
        self.name = next(j["name"] for j in catalog() if j["code"] == code)
        self.release = Release(
            source=Source(
                id=f"{code.lower()}-constitution",
                name=f"Constitution of {self.name}",
                publisher=site.publisher,
                is_official=True,
                url=site.url,
                license="Public domain (law is not subject to copyright)",
                attribution=None,
                retrieved_on=date.fromtimestamp(newest) if newest else date.today(),
                currency_note="As the state's own site showed it on the day we read it.",
            ),
            jurisdiction=Jurisdiction(code, self.name, "state"),
            corpus="constitution",
            scope="const:",
            expected_sections=len(self.found),
        )

    def records(self) -> Iterator[LawRecord]:
        seen: Counter[str] = Counter()
        for s in self.found:
            cite = (self.site.cite or _cite)(s)
            seen[cite] += 1
            # A few states have two sections with one number, or print a section as it is and as it will be.
            again = f" [{seen[cite]}]" if seen[cite] > 1 else ""
            path = [Level("constitution", "", f"Constitution of {self.name}")]
            if s.article:
                kind = "article" if re.match(r"[IVXLC]+\b|\d", s.article) else "part"
                path.append(Level(kind, s.article if kind == "article" else "", _name(s.article_name) or ("" if kind == "article" else s.article)))
            where = ", ".join(x for x in (s.article and f"Article {s.article}", s.part and f"Part {s.part}", s.number and f"Section {s.number}") if x)
            yield LawRecord(
                identifier=f"const:{cite}{again}",
                citation=f"{self.abbreviation} Const. {cite}{again}",
                section_number=s.number or s.article or None,
                heading=_name(s.heading) or _name(s.article_name) or where,
                text=s.text,
                path=tuple(path),
                source_url=s.url,
                raw_format="official_text",
            )


def _cite(s: Section) -> str:
    return ", ".join(x for x in (f"art. {s.article}", s.part and f"pt. {s.part}", s.number and f"§ {s.number}") if x)


def _name(heading: str | None) -> str:
    """A heading as a heading: no closing full stop, no shouting."""
    heading = (heading or "").strip(" .—–-")
    return heading.capitalize() if heading.isupper() and len(heading) > 4 else heading


# States whose sections are not cited as "art. I, § 2".


_ORDINALS = "First Second Third Fourth Fifth Sixth Seventh Eighth Ninth Tenth Eleventh Twelfth Thirteenth Fourteenth".split()
_ROMAN = "I II III IV V VI VII VIII IX X XI XII XIII XIV".split()


def _connecticut_cite(s: Section) -> str:
    return f"art. {_ORDINALS[_ROMAN.index(s.article)].lower()}" + (f", § {s.number}" if s.number else "") if s.article else "Preamble"


def _kansas(s: Section) -> str:
    return f"{s.article}, § {s.number}" if s.article == "Bill of Rights" else _cite(s)


def _maryland_cite(s: Section) -> str:
    return f"Decl. of Rts. art. {s.number}" if s.article == "DR" else _cite(s)


def _massachusetts(s: Section) -> str:
    if s.article == "Amendments":
        return f"amend. art. {s.number}"
    where = s.article.replace("First Part", "pt. 1").replace("Second Part", "pt. 2")
    return where + (f", art. {s.number}" if s.number else "")


def _michigan(s: Section) -> str:
    return f"Schedule, § {s.number}" if s.part else _cite(s)


def _new_jersey(s: Section) -> str:
    return ", ".join(x for x in (f"art. {s.article}", s.part and f"§ {s.part}", s.number and f"¶ {s.number}") if x)


def _vermont(s: Section) -> str:
    return f"ch. {s.article}, {'art.' if s.article == 'I' else '§'} {s.number}"


# States whose pages need more than following links.


def _california(get: Get) -> Iterator[Page]:
    """The state publishes all its law as tables in one 1.3 GB archive. We read
    the 26 MB that say where things are, and then only the constitution."""
    url = "https://downloads.leginfo.legislature.ca.gov/pubinfo_2025.zip"
    shown = "https://leginfo.legislature.ca.gov/faces/codes_displayText.xhtml?lawCode=CONS&article="
    archive = zipfile.ZipFile(BufferedReader(RemoteFile(url), 1 << 18))

    def table(name: str) -> list[list[str]]:
        rows = (line.split("\t") for line in archive.read(name).decode("utf-8").split("\n") if "`CONS`" in line)
        return [[cell.strip("`") for cell in row] for row in rows]

    names = {row[5]: re.sub(r"^ARTICLE \S+(?: [A-Z](?= ))? | \[.*$", "", row[6]) for row in table("LAW_TOC_TBL.dat")}
    rows = [row for row in table("LAW_SECTION_TBL.dat") if row[15] == "Y"]
    text = {row[14]: "" for row in rows}
    for entry in sorted((archive.getinfo(name) for name in text), key=lambda e: e.header_offset):
        text[entry.filename] = archive.read(entry).decode("utf-8")
    order = {article: n for n, article in enumerate(names)}
    rows.sort(key=lambda row: (order.get(row[12], 999), float(re.sub(r"\D*$", "", row[5].replace("½", ".5")) or 0) if row[5] != "NULL" else 0))
    article = None
    for row in rows:
        lines = [] if row[12] == article else [f"@Article {row[12]} {names.get(row[12], '')}"]
        article = row[12]
        if row[5] != "NULL":
            lines.append(f"@Section {row[5].rstrip('.')}")
        yield Page(
            shown + row[12].replace(" ", "+"),
            lines
            + html_lines(text[row[14]].encode(), "//p | //*[not(.//p)][not(ancestor::p)]")
            + ([f"({row[13].strip()})"] if row[13] != "NULL" else []),
        )


def _maryland(get: Get) -> Iterator[Page]:
    site = "https://mgaleg.maryland.gov/mgawebsite"
    tree = html.fromstring(get(f"{site}/Laws/Statutes").read_bytes())
    for option in tree.xpath("//select[@id='Articles']/option[starts-with(@value, 'c')]"):
        code, name = option.get("value"), option.text_content().split(" - (")[0].strip()
        section = next((n for n in ("1", "101", "1A") if _maryland_text(get, site, code, n)), None)
        numbered = re.match(r"([IVXLC]+(?:-[A-Z])?)\s*-\s*(.+)", name)
        yield Page(site, [f"Article {numbered[1]} - {numbered[2]}" if numbered else f"Article DR - {name}"])
        while section:
            url, lines = _maryland_text(get, site, code, section) or ("", [])
            if lines:
                yield Page(url, lines)
            answer = get(f"{site}/api/Laws/GetNext?articleCode={code}&sectionCode={section}&enactments=False").read_text()
            section = re.sub(r"<[^>]+>|\"|null", "", answer).strip()


def _maryland_text(get: Get, site: str, code: str, section: str) -> tuple[str, list[str]] | None:
    url = f"{site}/Laws/StatuteText?article={code}&section={section}&enactments=false"
    lines = html_lines(get(url).read_bytes(), "//*[@id='StatuteText']", "//*[@id='StatuteText']//div[contains(@class, 'row')]")
    return None if not lines or "File Not Found" in " ".join(lines) else (url, lines)


def _virginia(get: Get) -> Iterator[Page]:
    """The state publishes its constitution as one table, a row for each section."""
    site = "https://law.lis.virginia.gov"
    article = None
    with get(f"{site}/CSV/Constitution.csv").open(encoding="utf-8-sig", newline="") as table:
        for row in csv.DictReader(table):
            lines = [] if row["ArticleId"] == article else [f"@{row['Article'].strip(' .')} {row['ArticleName']}"]
            article = row["ArticleId"]
            if row["SectionName"]:
                lines.append(f"@{row['SectionName'].strip()} {row['SectionTitle']}")
            number = row["SectionName"].strip(" .").removeprefix("Section ").lower()
            page = f"{site}/constitution/article{article}/section{number}/" if number else f"{site}/constitution/"
            yield Page(page, lines + html_lines(f"<div>{row['SectionText']}</div>".encode(), "/*"))


def _virginia_cite(s: Section) -> str:
    return f"Schedule, § {s.number}" if s.article == "Schedule" else _cite(s)


def _connecticut(get: Get) -> Iterator[Page]:
    """The state prints its 1965 text, 35 amendments and then, last, one text with
    all of them worked in, which is the one that says what the law is now."""
    url = "https://www.cga.ct.gov/asp/Content/constitutions/Constitution_State_CT.pdf"
    xml = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", str(get(url))], check=True, capture_output=True, timeout=300).stdout
    root = etree.fromstring(xml, etree.XMLParser(recover=True, load_dtd=False, no_network=True))
    size = {f.get("id"): int(f.get("size")) for f in root.iter("fontspec")}
    lines: list[str] = []
    for page in root.iter("page"):
        top = -99
        for x in page.iter("text"):
            if size[x.get("font")] != 16:  # case notes, page heads and note numbers are set smaller
                continue
            text = " ".join("".join(x.itertext()).split())
            if abs(int(x.get("top")) - top) <= 6 and lines:
                lines[-1] = f"{lines[-1]} {text}".strip()
            elif text:
                lines.append(text)
            top = int(x.get("top"))
    start = max(i for i, line in enumerate(lines) if line == "PREAMBLE.")
    out: list[str] = []
    heading = ""
    for line in lines[start + 1 :]:
        if line.startswith("(") and line[1:2].isupper() or heading and not heading.endswith(")"):
            heading = f"{heading} {line}".strip()
        elif m := re.match(r"ARTICLE ([A-Z]+)\.$", line):
            out.append(f"ARTICLE {_ROMAN[_ORDINALS.index(m[1].capitalize())]}.")
        elif m := re.match(r"Sec\. (\d+\w?)\. (.*)", line):
            heading = re.sub(r"(?<=[a-z])- (?!year)", "", heading.strip("()"))  # words cut at a line's end
            out += [f"Section {m[1]}. {heading}", m[2]]
            heading = ""
        else:
            out.append(line)
            heading = ""
    yield Page(url, out)


def _mississippi(get: Get) -> Iterator[Page]:
    url = "https://www.sos.ms.gov/sites/default/files/publications/Mississippi_Constitution.pdf"
    lines, kept, article = pdf_lines(get(url)), [], ""
    names = {line.split(".")[0] for line in re.findall(r"(?m)^ARTICLE \d+\n([A-Z ]+)$", "\n".join(lines))}
    i = 0
    while i < len(lines):
        head, page_head = [], lines[i].isdigit()
        if page_head:  # a page number: what follows names the article that starts on the page
            i += 1
            while i < len(lines) and (
                lines[i].isupper()
                and any(n.startswith(lines[i]) for n in names)
                or re.match(r"ART\. \d|ARTICLE \d+$|MISSISSIPPI CONSTITUTION$", lines[i])
            ):
                head.append(lines[i])
                i += 1
        else:
            head = [lines[i]]
            i += 1
        number = next((x for x in head if re.match(r"ARTICLE \d+$", x)), article)
        # ... so it starts one only when a section comes next.
        if not page_head or number != article and i < len(lines) and lines[i].startswith(("SECTION", "IN GENERAL")):
            kept += [number, *head[-1:]] if page_head else head
            article = number
    yield Page(url, kept)


def _south_dakota(get: Get) -> Iterator[Page]:
    raw = json.loads(get("https://sdlegislature.gov/api/Statutes/Statute/0N?all=true").read_text())
    for number in dict.fromkeys(re.findall(r"Statute=(0N-\d+)\"", raw["Html"])):
        # One file per article: a page that lists its sections, then a page for each.
        joined = get(f"https://sdlegislature.gov/api/Statutes/{number}.html?all=true").read_bytes().decode("utf-16-le")
        pages = []
        for page in re.findall(r"(?i)<body>.*?</body>", joined, re.S):
            page = re.sub(r'(class="\w*(?:SENU|CL)">[^<]*</span>)', r"\1<br>", page)  # the newer pages' number and heading
            spaced = re.sub(r"\n\s*\n", "<br>", re.sub(r"<!--.*?-->", "", page, flags=re.S))
            pages.append([x for x in html_lines(f"<html>{spaced}</html>".encode()) if not re.match(r"Article \w+$", x)])
        lines = [*(pages[0][:2] if pages[1:] else pages[0]), *(x for page in pages[1:] for x in page)]
        yield Page(f"https://sdlegislature.gov/Constitution/{number}", lines)


def _iowa(get: Get) -> Iterator[Page]:
    """The codified version: its address changes with each edition."""
    index = "https://www.legis.iowa.gov/law/statutory/constitution"
    links = html.fromstring(get(index).read_bytes()).xpath("//a[contains(., 'Constitution - Codified')]/@href")
    url = urljoin(index, links[0])
    yield Page(url, pdf_lines(get(url), "-raw"))


def _utah(get: Get) -> Iterator[Page]:
    base = "https://le.utah.gov/xcode"
    wrapper = get(f"{base}/constitution.html").read_text(errors="replace")
    current = re.search(r"versionArr\s*=\s*\[\s*\[\s*['\"]([^'\"]+\.html)", wrapper)[1]

    def children(url: str) -> list[tuple[str, str]]:
        out = []
        for row in html.fromstring(get(url).read_bytes()).xpath("//*[@id='childtbl']//tr[.//a/@href]"):
            path, _, version = row.xpath(".//a/@href")[0].partition("?v=")
            folder = urljoin(f"{base}/", path).rsplit("/", 1)[0]
            out.append((" ".join(row.text_content().split()), f"{folder}/{version}.html"))
        return out

    furniture = "//*[@id='childtbl' or @id='topnavtbl' or @id='parenttbl' or @id='breadcrumb']"
    for name, article in children(f"{base}/{current}"):
        if not name.startswith("Article"):
            continue
        yield Page(article, [name])
        sections = [url for _, url in children(article)]
        for url in sections or [article]:
            lines = html_lines(get(url).read_bytes(), "//*[@id='content']", furniture)
            # "Effective until 1/1/2027" stands above the section it speaks of.
            dates = [x for x in lines if re.match(r"Effective (until )?[\d/]+$", x)]
            yield Page(url, [x for x in lines if x not in dates] + [f"[{x}]" for x in dates])


# A reader that already knows where each article and section starts says so with these marks.
_MARKED = {"article": r"⁂A (?P<num>[^|]*)\|(?P<name>.*)$", "section": r"⁂S (?P<num>[^|]*)\|(?P<rest>.*)$"}


def _alabama(get: Get) -> Iterator[Page]:
    """The state's own list of every article and section, in pages of 500. After
    the constitution proper come the amendments that hold for one county."""
    url, rows = "https://alaleg.gov/api/constitution?page=", []
    for n in range(1, 50):
        rows += (more := json.loads(get(f"{url}{n}").read_text("utf-8")))
        if len(more) < 500:
            break
    names: dict[str, tuple[str, str]] = {}
    for row in sorted(rows, key=lambda r: int(r["sortOrder"])):
        if row["type"] != "Section":
            # A county's chapters and articles only group its sections.
            name = (row["catchLine"] or "").strip(" .")
            names[row["codeId"]] = {"Article": (row["displayId"], name), "Title": (name, "")}.get(row["type"]) if row["parentId"] is None or row["type"] == "Title" else names[row["parentId"]]
            continue
        heading = (row["catchLine"] or "").strip()
        if row["content"] and not re.match(r"(Repealed|Reserved)\b|.*\(Repealed\)", heading):
            article, name = names[row["parentId"]]
            yield Page("https://alison.legislature.state.al.us/constitution", [f"⁂A {article}|{name}", f"⁂S {row['displayId']}|{heading}", *html_lines(f"<div>{row['content']}</div>".encode(), "/*")])


def _alabama_cite(s: Section) -> str:
    return f"art. {s.article}, § {s.number}" if re.fullmatch("[IVXLC]+", s.article) else f"{s.article}, § {s.number}"


_HAWAII_NOTES = re.compile(r"(?:Revision |Editor's )?Notes?$|Cross References?$|Attorney General Opinions?$|Law Journals and Reviews$|Case Notes$|Rules? of Court$|Previous$|Research and Practice|Vol01_", re.I)


def _colorado(get: Get) -> Iterator[Page]:
    """The state's annotated volume, without its tables of contents and the old
    sections that its notes quote in full."""
    for page in one_html("https://olls.info/crs/crs2026-title-00.htm")(get):
        lines, quoting = [], False
        for line in page.lines:
            quoting = line.startswith("Historical background of") or quoting and line != "ANNOTATION"
            if quoting or re.match(r"Sec\. \d+\w*\. ", line):
                continue
            # "Section 44. 1." is how the page prints section 44.1.
            lines += ["ARTICLE SCHEDULE", line] if line == "Schedule" else [re.sub(r"^(Section \d+)\. (\d+\.) ", r"\1.\2 ", line)]
        yield Page(page.url, lines)


def _hawaii(get: Get) -> Iterator[Page]:
    index = "https://data.capitol.hawaii.gov/hrscurrent/Vol01_Ch0001-0042F/05-CONST/"
    files = (a.rpartition("/")[2] for a in html.fromstring(get(index).read_bytes()).xpath("//a/@href"))
    names: dict[str, str] = {}
    for file in sorted({f for f in files if re.match(r"CONST_\d{4}-.*\.htm$", f)}):
        lines = html_lines(get(index + file).read_bytes())
        article = _numeral(int(file[6:10]))
        if lines[0] == f"ARTICLE {article}":  # only the first file of an article names it
            names[article] = lines[1]
        out = [f"⁂A {article}|{names.get(article, '')}"]
        at = next((i for i, line in enumerate(lines) if re.match(r"\[?Sections? \[?\d", line)), None)
        if at is None:  # an article of one section, which has no number
            at = lines.index("Note") + 2 if "Note" in lines else 2
            body = lines[at:]
        else:
            m = re.match(r"\[?Sections? \[?([\d.]+)\]?\.\]?\s*(.*)", lines[at])
            out.append(f"⁂S {m[1].rstrip('.')}|{lines[at - 1] if at else ''}")
            body = [m[2], *lines[at + 1 :]]
        end = next((i for i, line in enumerate(body) if _HAWAII_NOTES.match(line)), len(body))
        if not re.match(r"\[(?:Omitted|Repealed|Reserved)|REPEALED", body[0]):
            yield Page(index + file, out + [line for line in body[:end] if line])


def _numeral(n: int) -> str:
    return "".join("X" * (n // 10)) + ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")[n % 10]


SITES: dict[str, Site] = {
    "AL": Site("Alabama Legislature", "https://alison.legislature.state.al.us/constitution", _alabama, **_MARKED, sections=1157, cite=_alabama_cite, pause=10),  # seconds, as the site asks
    "AK": Site(
        "Alaska Legislature",
        "https://akleg.gov/docs/pdf/Alaska_Constitution.pdf",
        one_pdf("https://akleg.gov/docs/pdf/Alaska_Constitution.pdf"),
        article=r"ARTICLE (?P<num>[IVX]+)\s*[-–]?\s*(?P<name>.*)$",
        notes=r"Article [IVX]+ ?[-–,]",
        stop="Constitutional Convention Delegates$",
        wrapped=True,
        start="Preamble$",
        drop=r"\d+$",
        section=r"§\s*\d+\.(?P<num>\d+[A-Z]?)\s*[-–—.]\s*(?P<rest>.*)$",
        sections=216,
    ),
    "AZ": Site(
        "Arizona Legislature",
        "https://www.azleg.gov/constitution/",
        linked(
            "https://www.azleg.gov/constitution/",
            r"constitution/?\?article=[\d.]+$",
            r"/const/[\d.]+/.*\.htm$",
            address=(r"^.*docName=", ""),
            label=(r"^.*/const/([\d.]+)/([\d.]+?)\.htm$", r"Article \1, Section \2"),
        ),
        article=r"(?!)(?P<num>)(?P<name>)",
        section=r"Article (?P<art>[\d.]+), Section (?P<num>[\d.]+\w*)(?P<rest>)$",
        heading="next",
        sections=284,
    ),
    "CA": Site(
        "California Office of Legislative Counsel",
        "https://leginfo.legislature.ca.gov/faces/codesTOCSelected.xhtml?tocCode=CONS",
        _california,
        section=r"@Section (?P<num>\S+)(?P<rest>)$",
        article=r"@Article (?P<num>[IVXL]+(?: [A-Z])?) (?P<name>.*)$",
        heading=None,
        sections=376,
    ),
    "CO": Site(
        "Colorado Office of Legislative Legal Services",
        "https://content.leg.colorado.gov/publication-search",
        _colorado,
        start=r"ARTICLE I$",
        article=r"ARTICLE (?P<num>[IVXL]+|SCHEDULE)(?P<name>)$",
        name_next=True,
        section=rf"Section {NUMBER}\. (?P<rest>.*)$",
        notes=r"(Source|Editor's note|Cross references|Law reviews)\s*:|ANNOTATION$|Law reviews\.",
        omit=r"\((Repealed|Deleted by amendment)\)",
        sections=367,
        cite=lambda s: f"sched. § {s.number}" if s.article == "SCHEDULE" else _cite(s),
    ),
    "CT": Site(
        "Connecticut General Assembly",
        "https://www.cga.ct.gov/asp/Content/constitutions/Constitution_State_CT.pdf",
        _connecticut,
        name_next=True,
        wrapped=True,
        cite=_connecticut_cite,
        sections=109,
    ),
    "DE": Site(
        "State of Delaware",
        "https://delcode.delaware.gov/constitution/index.html",
        linked("https://delcode.delaware.gov/constitution/index.html", r"constitution-\d+\.shtml"),
        section=rf"§\s*{NUMBER}\.\s*(?P<rest>.*)$",
        sections=205,
    ),
    "FL": Site(
        "Florida Senate",
        "https://www.flsenate.gov/Laws/Constitution",
        one_html("https://www.flsenate.gov/Laws/Constitution"),
        scrub=((r"^SECTION (?=1[678]\. (?:Bonds; land|Board of admin|School bonds))", "Section "),),
        start=r"ARTICLE I$",
        heading="dash",
        name_next=True,
        section=rf"SECTION {NUMBER}\.\s*(?P<rest>.*—.*)$",
        drop=r"SECTION \w+\.[^—]*$|Sec\.$",
        sections=207,
    ),
    "HI": Site("Hawaii State Legislature", "https://data.capitol.hawaii.gov/hrscurrent/Vol01_Ch0001-0042F/05-CONST/", _hawaii, **_MARKED, sections=168),
    "IA": Site(
        "Iowa Legislature",
        "https://www.legis.iowa.gov/law/statutory/constitution",
        _iowa,
        wrapped=True,
        name_next=True,
        start=r"ARTICLE I\.$",
        heading="sentence",
        part=r"(?P<num>1ST|2ND)\. ",
        drop=r"\d+$|[ivx]+$|CONSTITUTION OF THE STATE OF IOWA|ART\. [IVX]+, §",
        notes=r"Referred to in|See |For ",
        sections=193,
    ),
    "ID": Site(
        "Idaho Legislature",
        "https://legislature.idaho.gov/statutesrules/idconst/",
        linked("https://legislature.idaho.gov/statutesrules/idconst/", r"idconst/Art[IVXLC]+/?$", r"idconst/Art[IVXLC]+/Sect[^/]+/?$"),
        heading="sentence",
        drop=r"pecnv\.out|How current|Search |CONSTITUTION OF|Section \w+$",
        sections=234,
    ),
    "IN": Site(
        "Indiana General Assembly",
        "https://iga.in.gov/publications/indiana_constitution/Constitution%20(as%20amended%202024).pdf",
        one_pdf("https://iga.in.gov/publications/indiana_constitution/Constitution%20(as%20amended%202024).pdf"),
        wrapped=True,
        heading=None,
        name_next=True,
        sections=195,
    ),
    "KS": Site(
        "Kansas Secretary of State",
        "https://sos.ks.gov/Pubs/Publications/Kansas-Constitution.pdf",
        one_pdf("https://sos.ks.gov/Pubs/Publications/Kansas-Constitution.pdf"),
        start="Article Bill of Rights",
        scrub=(("^BILL OF RIGHTS$", "Article Bill of Rights: "),),
        article=r"Article (?P<num>\d+|Bill of Rights): ?(?P<name>.*?)[.\s\d]*$",
        wrapped=True,
        drop="Bill of Rights",
        heading="stop",
        cite=_kansas,
        sections=178,
    ),
    "KY": Site(
        "Kentucky Legislature",
        "https://apps.legislature.ky.gov/law/constitution",
        linked("https://apps.legislature.ky.gov/law/constitution", r"ViewConstitution\?rsn="),
        section=r"Section (?P<num>\d+\w?)(?:\s+(?P<rest>[A-Z].*))?$",
        heading="stop",
        wrapped=True,
        cite=lambda s: f"§ {s.number}",
        sections=241,
    ),
    "LA": Site(
        "Louisiana Senate",
        "https://senate.la.gov/Documents/LAConstitution.pdf",
        one_pdf("https://senate.la.gov/Documents/LAConstitution.pdf", "-raw"),
        wrapped=True,
        heading="line",
        article=r"ARTICLE (?P<num>[IVXLC]+)\.\s*(?P<name>.*)$",
        start=r"ARTICLE I\.",
        name_next=True,
        section=r"§\s*(?P<num>\d+(?:\.\d+)?)\. (?P<rest>.*)$",
        text=r"(?P<number>Section \d+(?:\.\d+)?\.)|\(1\)|\([A-Z]\)|Preamble|\[?Repealed",
        drop=r"PART [IVX]+\.?$|[A-Z][A-Z ,;&]+$|Compiled from the La\. Senate|\(As amended through calendar year|-\d+-$",
        sections=337,
    ),
    "MA": Site(
        "Massachusetts General Court",
        "https://malegislature.gov/Laws/Constitution",
        one_html("https://malegislature.gov/Laws/Constitution"),
        heading=None,
        consecutive=True,
        start="@First Part",
        stop=r"Note\.$",
        scrub=(
            (r"^PART THE FIRST$", "@First Part"),
            (r"^Chapter ([IVX]+)[,.].*?(?:Section ([IVX]+)\.?.*)?$", r"@Second Part, ch. \1, § \2"),
            (r", §$", ""),
            (r"^ARTICLES OF AMENDMENT\.?$", "@Amendments"),
        ),
        article=r"@(?P<num>.*?)(?P<name>)$",
        section=r"Article (?P<num>[IVXLC]+)\.\s*(?P<rest>.*)$",
        cite=_massachusetts,
        sections=221,
    ),
    "MD": Site(
        "Maryland General Assembly",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/Statutes",
        _maryland,
        article=r"Article (?P<num>DR|[IVXLC]+(?:-[A-Z])?) - (?P<name>.*)$",
        section=r"§?\s*(?P<num>(?<=§)\d+\w*(?:-\w+)?)\.(?P<rest>.*)$",
        heading=None,
        drop=r"Article - ",
        cite=_maryland_cite,
        sections=306,
    ),
    "ME": Site(
        "Maine Legislature",
        "https://legislature.maine.gov/ros/LawsOfMaine/Content/documents/2024%20Constitution%20of%20Maine.pdf",
        one_pdf("https://legislature.maine.gov/ros/LawsOfMaine/Content/documents/2024%20Constitution%20of%20Maine.pdf"),
        wrapped=True,
        heading="sentence",
        name_next=True,
        part=r"Part (?P<num>First|Second|Third)\.$",
        drop=r"CONSTITUTION OF MAINE$|\d+$",
        sections=152,
    ),
    "MI": Site(
        "Michigan Legislative Council",
        "https://www.legislature.mi.gov/documents/publications/constitution.pdf",
        one_pdf("https://www.legislature.mi.gov/documents/publications/constitution.pdf"),
        wrapped=True,
        part=r"(?P<num>SCHEDULE) (?P<rest>To insure.*)",
        scrub=((r"^SCHEDULE AND TEMPORARY PROVISIONS$", ""), (r"^(?=To insure the orderly transition)", "SCHEDULE ")),
        heading="stop",
        start="ARTICLE I$",
        start_at=2,
        stop="INDEX$",
        name_next=True,
        section=r"§\s*(?P<num>\d+\w?)(?:\s+(?P<rest>.*))?$",
        drop=r"\d+$|Sched\. §|Art\. [IVX]+,? §",
        text=r"(?P<number>Sec\. \d+\w?\.)",
        notes=r"(?:Former Constitution|Compiler|Editor|Constitutionality|Transfer of|Effective date|Severability)",
        cite=_michigan,
        sections=280,
    ),
    "MN": Site(
        "Minnesota Office of the Revisor of Statutes",
        "https://www.revisor.mn.gov/constitution/",
        one_html("https://www.revisor.mn.gov/constitution/"),
        name_next=True,
        start=r"ARTICLE I$",
        sections=137,
    ),
    "MS": Site(
        "Mississippi Secretary of State",
        "https://www.sos.ms.gov/sites/default/files/publications/Mississippi_Constitution.pdf",
        _mississippi,
        wrapped=True,
        stop="ADDITIONAL SECTIONS OF THE CONSTITUTION|ARTICLE 16$",  # the last is the medical marijuana article, which the state's supreme court held void in 2021
        scrub=((r"MISSISSIPPI CONSTITUTION$|ART[.,] \d+, SEC.*|^\d+$", ""),),
        ordered=True,
        heading="stop",
        start="ARTICLE 1$",
        name_next=True,
        article=r"ARTICLE (?P<num>\d+)\.?(?P<name>)$",
        section=r"SECTION (?P<num>\d+(?:[\w-]|\.(?=\d))*)\.\s*(?P<rest>.*)$",
        notes=r"NOTE:|Editor|SOURCES:",
        drop=r"(?:IN GENERAL|SCHEDULE)[. \d]*$",
        cite=lambda s: f"art. {s.article}, § {s.number}",
        sections=302,
    ),
    "MT": Site(
        "Montana Legislature",
        "https://mca.legmt.gov/bills/mca/title_0000/chapters_index.html",
        linked(
            "https://mca.legmt.gov/bills/mca/title_0000/chapters_index.html",
            r"title_0000/article_\w+/parts_index",
            r"title_0000/article_\w+/part_\w+/sections_index",
            r"section_\w+/[\d-]+\.html",
            root="//div[contains(@class,'mca-content')]",
            skip="//h1|//*[@class='section-title-title' or @class='section-part-title']",
        ),
        heading="sentence",
        part=r"(?P<num>TRANSITION SCHEDULE)$",
        sections=168,
    ),
    "NC": Site(
        "North Carolina General Assembly",
        "https://www.ncleg.gov/EnactedLegislation/Constitution/NCConstitution.html",
        one_html("https://www.ncleg.gov/EnactedLegislation/Constitution/NCConstitution.html"),
        name_next=True,
        sections=155,
    ),
    "ND": Site(
        "North Dakota Legislative Council",
        "https://ndlegis.gov/constitution",
        linked("https://ndlegis.gov/constitution", r"constit/a\d+\.pdf"),
        wrapped=True,
        heading=None,
        name_next=True,
        sections=204,
    ),
    "NE": Site(
        "Nebraska Legislature",
        "https://nebraskalegislature.gov/laws/browse-constitution.php",
        one_html("https://nebraskalegislature.gov/laws/display-fullconst.php?print=true"),
        notes="Annotations?$",
        section=r"(?P<art>[IVXLC]+[A-Z]?)-(?P<num>\d+[A-Z]?)\. (?P<rest>.*)$",
        sections=238,
    ),
    "NJ": Site(
        "New Jersey Legislature",
        "https://njleg.state.nj.us/constitution",
        one_html("https://njleg.state.nj.us/constitution"),
        heading=None,
        name_next=True,
        part=r"(?i:section) (?P<num>[IVX]+)$",
        section=r"(?P<num>\d+)\.\s*(?P<rest>.*)$",
        notes=r"Article [IVX]+, (?i:section|paragraph)",
        cite=_new_jersey,
        sections=209,
    ),
    "NM": Site(
        "New Mexico Secretary of State",
        "https://www.sos.nm.gov/wp-content/uploads/2025/01/NM_Constitution_-2025-for-SOS.pdf",
        one_pdf("https://www.sos.nm.gov/wp-content/uploads/2025/01/NM_Constitution_-2025-for-SOS.pdf"),
        wrapped=True,
        scrub=((r"\s*\d\d/\d\d/\d\d \d+:\d\d [AP]M$", ""),),
        heading="stop",
        start=r"ARTICLE I$",
        name_next=True,
        article=r"ARTICLE (?P<num>[IVXLC]+)(?: [–-] ?)?(?P<name>.*)$",
        drop=r"\d+$|Article [IVXLC]+ [–-]|© 20|All rights reserved|NM_Const",
        sections=265,
    ),
    "NV": Site(
        "Nevada Legislature",
        "https://www.leg.state.nv.us/const/nvconst.html",
        one_html("https://www.leg.state.nv.us/const/nvconst.html"),
        article=r"ARTICLE\.?\s+(?P<num>[IVXLC\d]+)\b[.\s–—-]*(?P<name>.*)$",
        section=r"(?:Section|Sec)\s*[.:]\s*(?P<num>\d+[A-Z]?)\.\s*(?P<rest>.*)$",
        heading="sentence",
        part=r"\[?(?P<num>ELECTION ORDINANCE)",
        start=r"ARTICLE\. 1",
        sections=226,
    ),
    "OH": Site(
        "Ohio Legislative Service Commission",
        "https://codes.ohio.gov/ohio-constitution",
        linked("https://codes.ohio.gov/ohio-constitution", r"ohio-constitution/article-\d+$"),
        section=r"Article [IVXLC]+, Section (?P<num>\d+\w*)\s*\|\s*(?P<rest>.*)$",
        drop=r"Effective:$|[A-Z][a-z]+ \d+, \d{4}$|Section$|Ohio Constitution|Expand All|Skip to main",
        sections=226,
    ),
    "OK": Site(
        "Oklahoma Senate",
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/AllOKConstitutionArticles.rtf",
        one_rtf("https://www.oklegislature.gov/OK_Statutes/CompleteTitles/AllOKConstitutionArticles.rtf"),
        article=r"(?:ARTICLE|Article) (?P<num>[IVX]+-?[A-Z]?) ?[-–] ?(?P<name>.*)$",
        section=r"(?:SECTION|Section) (?P<art>[IVX]+-?[A-Z]?)-(?P<num>\d+(?:[\w.]*\w)?)\.\s*(?P<rest>.*)$",
        start=r"PREAMBLE$",
        omit="See the following versions",
        drop=r".*\t?\d+$(?<=\t)|OC \d+-",
        sections=457,
    ),
    "OR": Site(
        "Oregon Legislature",
        "https://www.oregonlegislature.gov/bills_laws/Pages/OrConst.aspx",
        one_html("https://www.oregonlegislature.gov/bills_laws/Pages/OrConst.aspx"),
        article=r"ARTICLE\s+(?P<num>[IVXLC]+(?:-[A-Z])?\s*(?:\((?:\d|Amended|Original)\))?)\s*(?P<name>)$",
        name_next=True,
        heading="sentence",
        start="ARTICLE I$",
        stop="Side Buttons$",
        drop=r"Note:|2\. Erection of state house prior to 1865$",
        sections=376,
    ),
    "PA": Site(
        "Pennsylvania General Assembly",
        "https://www.legis.state.pa.us/WU01/LI/LI/CT/HTM/00/00.001..HTM",
        many([f"https://www.legis.state.pa.us/WU01/LI/LI/CT/HTM/00/00.{n:03d}..HTM" for n in range(1, 12)]),
        drop=r"00c[\w.]+$",
        name_next=True,
        heading="stop",
        scrub=(("^COURTS OTHER THAN IN THE CITY OF PHILADELPHIA$", "Schedule"),),
        part=r"(?P<num>Schedule)$",
        notes=r"(?:\d{4} (?:Partial |Unconstitutionality|Repeals?|Amendments?).*|Adoption|Cross References|Vacancy in Existing Office|Prior Provisions|Initial Terms of Office|References in Text|Selection of President Judge|Suspension by Court Rule|Applicability|Explanation|Number of)\.?",
        sections=203,
    ),
    "RI": Site(
        "Rhode Island General Assembly",
        "https://www.rilegislature.gov/riconstitution/Constitution/ConstFull.aspx",
        one_html("https://www.rilegislature.gov/riconstitution/Constitution/ConstFull.aspx"),
        name_next=True,
        sections=122,
    ),
    "SC": Site(
        "South Carolina Legislature",
        "https://www.scstatehouse.gov/scconstitution/scconst.php",
        linked("https://www.scstatehouse.gov/scconstitution/scconst.php", r"/A\d+\.pdf$"),
        wrapped=True,
        scrub=((r"^(SECTION \d+)\. ?([A-Z])\. ", r"\1\2. "),),
        heading="stop",
        article=r"ARTICLE (?P<num>[IVXLC]+(?:-[A-Z])?)\.?(?P<name>)$",
        name_next=True,
        notes=r"Editor[’']s Note",
        sections=231,
    ),
    "SD": Site("South Dakota Legislature", "https://sdlegislature.gov/Constitution", _south_dakota, name_next=True, heading="stop", sections=265),
    "TX": Site(
        "Texas Legislative Council",
        "https://tcss.legis.texas.gov/resources/CN/htm/CN.1.htm",
        many([f"https://tcss.legis.texas.gov/resources/CN/htm/CN.{n}.htm" for n in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 17]]),
        heading="caps",
        sections=508,
    ),
    "UT": Site(
        "Utah Legislature",
        "https://le.utah.gov/xcode/constitution.html",
        _utah,
        article=r"Article (?P<num>[IVXLC]+)(?=[A-Z][a-z])(?P<name>.*)$",
        section=r"Article [IVXLC]+, Section (?P<num>\d+(?:[\w-]|\.(?=\d))*)\.\s*(?P<rest>.*)$",
        drop=r"<< Previous|Download Options|Next \(|Article [IVXLC]+$|Article [IVXLC]+ Section \S+$",
        sections=188,
    ),
    "VT": Site(
        "Vermont Legislature",
        "https://legislature.vermont.gov/statutes/constitution-of-the-state-of-vermont",
        one_html("https://legislature.vermont.gov/statutes/constitution-of-the-state-of-vermont"),
        article=r"CHAPTER (?P<num>[IVX]+)\.?\s*(?P<name>.*)$",
        section=r"(?:Article|§) (?P<num>\d+\w?)\.\s*(?P<rest>.*)$",
        start="CHAPTER I$|CHAPTER I\\.",
        stop="The Vermont General Assembly$",
        cite=_vermont,
        sections=98,
    ),
    "VA": Site(
        "Virginia Code Commission",
        "https://law.lis.virginia.gov/constitution/",
        _virginia,
        article=r"@(?:Article )?(?P<num>[IVX]+|Schedule)\s*(?P<name>.*)$",
        section=r"@Section (?P<num>\d+(?:-[A-Z])?)\.\s*(?P<rest>.*)$",
        cite=_virginia_cite,
        sections=130,
    ),
    "WA": Site(
        "Washington State Code Reviser",
        "https://leg.wa.gov/media/o3fg0ey1/washington-state-constitution.pdf",
        one_pdf("https://leg.wa.gov/media/o3fg0ey1/washington-state-constitution.pdf"),
        wrapped=True,
        start="PREAMBLE$",
        start_at=2,
        stop="CERTIFICATE$",
        name_next=True,
        article=r"ARTICLE (?P<num>[IVXLC]+)(?P<name>)$",
        section=r"SECTION (?P<num>\d+[A-Z]?(?:\(\w\))?)\.?\s+(?P<rest>[A-Z].*)$",
        heading="caps",
        scrub=((r"(?<=[a-z])\s*\d+/\d+/\d{4} \d+:\d+ [AP]M$", "-"), (r"\s*\d+/\d+/\d{4} \d+:\d+ [AP]M$", "")),
        drop=r"\[ \d+ \]$|Article [IVXLC]+ Section \d+\w?(?:\(\w\))?$",
        notes=r"Amendment \d+|Original text|Note:|Reviser's note",
        sections=275,
    ),
    "WV": Site(
        "West Virginia Legislature",
        "https://home.wvlegislature.gov/constitution-of-west-virginia/",
        one_html("https://home.wvlegislature.gov/constitution-of-west-virginia/"),
        section=r"(?:\d+-)?(?P<num>(?<=-)\d+[a-z]?|AMD-\d+)\.\s*(?P<rest>.*)$",
        start="ARTICLE I$",
        name_next=True,
        stop=r"Contents$",
        sections=222,
    ),
    "WY": Site(
        "Wyoming Legislature",
        "https://wyoleg.gov/statutes/compress/title97.pdf",
        one_pdf("https://wyoleg.gov/statutes/compress/title97.pdf", "-layout"),
        wrapped=True,
        heading="stop",
        section=r"Article (?P<art>\d+), Section (?P<num>\d+\w?)\s*(?P<rest>.*)$",
        sections=317,
    ),
}
