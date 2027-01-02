"""State regulations whose sites serve their pages as data: Montana, Kansas,
Idaho, Indiana, Nebraska, Utah and Delaware; Florida's Word files; Michigan's PDFs;
West Virginia's Word files; and Arkansas's pages, one rule each."""

from __future__ import annotations

import base64
import json
import re
import subprocess
import tempfile
import zipfile
from collections.abc import Iterator
from itertools import zip_longest
from pathlib import Path
from urllib.parse import quote, quote_plus, urljoin

from lxml import html

from law_engine.model import Level
from law_engine.sources.regulation_text import GONE, Rule, Shelf, flat, layout, lines_of, paragraphs, styled_paragraphs, tidy_name, tree


def _json(path: Path):
    return json.loads(path.read_text("utf-8-sig"))


def montana(shelf: Shelf) -> Iterator[Rule]:
    base = "https://rules.mt.gov/api/policy-library-public/collections/aec52c46-128e-4279-9068-8af5d5432d74"
    for title in _json(shelf.fetch(base))["childSections"]:
        names = {}
        for chapter in _json(shelf.fetch(f"{base}/sections/{title['uuid']}"))["childSections"]:
            names[chapter["sectionId"]] = tidy_name(chapter["name"])
            for sub in _json(shelf.fetch(f"{base}/sections/{chapter['uuid']}"))["childSections"]:
                names[sub["sectionId"]] = tidy_name(sub["name"])
        for folders, pdf in _library(shelf, base, title):
            chapter, sub = (*folders, "", "")[1:3]
            path = (Level("title", title["sectionId"], tidy_name(title["name"])), Level("chapter", chapter, names.get(chapter, "")),
                    *([Level("subchapter", sub, names.get(sub, ""))] if sub else []))
            yield from montana_rule(shelf, layout(pdf), path, "https://rules.mt.gov/browse/collections/" + base.rsplit("/", 1)[1])


def montana_rule(shelf: Shelf, page: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    head, _, body = page.strip().partition("\n\n")
    if m := re.match(r"(\d+\.\d+[A-Z]?\.\d+[A-Z]?)\s+(.*)", flat(head)):
        text = "\n".join(paragraphs(re.split(r"\n\s*(?:Authorizing statute\(s\)|Implementing statute\(s\)|History):", "\n" + body)[0]))
        heading = m[2]
        # A rule of one paragraph starts in the line of its heading, which alone is in capitals.
        if not text and (run := re.match(r"((?:[^\sa-z]+\s+){1,40}?)(?=(?:[A-Z]?[a-z]|\(\d\)\s|A\s[a-z]))(.+)", heading)):
            heading, text = run[1], run[2]
        yield from _rule(shelf, m[1], heading, text, path, url)


def kansas(shelf: Shelf) -> Iterator[Rule]:
    base = "https://rules.ks.gov/api/policy-library-public/collections/0ae1e448-f5a1-4e09-9d6d-a488ac7c284a"
    for agency in _json(shelf.fetch(base))["childSections"]:
        for _, pdf in _library(shelf, base, agency):
            path = (Level("agency", agency["sectionId"], tidy_name(re.sub(r"^Agency \S+\s*[-—–:]\s*", "", agency["name"]))),)
            yield from kansas_rule(shelf, layout(pdf), path, "https://rules.ks.gov/browse/collections/" + base.rsplit("/", 1)[1])


def kansas_rule(shelf: Shelf, page: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    page = re.split(r"\n\s*\*{3,}\s*Authenticated", page)[0]
    if not (m := re.search(r"^[ \t]*(\d+[a-z]?-\d+[a-z]?-\d+[a-z]*(?:-\d+[a-z]*)?)\.\s+", page, re.M)):
        return
    if article := re.search(r"Article\s+(\w+)\.?\s*[—–-]+\s*(.*)", flat(page[: m.start()]), re.I):
        path = (*path, Level("article", article[1], tidy_name(article[2])))
    # The authority and history close the rule, in one last bracket.
    body = re.sub(r"\n?[ \t]*\((?:Authorized|Implementing)\b(?:(?!\n[ \t]*\((?:Authorized|Implementing)\b).)*\Z", "", page[m.end():].rstrip(), flags=re.S | re.I)
    lines = paragraphs(body, indented=True)
    heading, text = _run_in(lines)
    history = page[m.end() + len(body):]
    if re.match(r"This (?:rule and )?regulation (?:shall (?:be|expire)|is|was)\b(?: (?:hereby )?revoked)?", heading) or not text and re.search(r"revoked\s+\w+\.?\s+\d+,\s+\d{4}\.\)\s*$", history):
        shelf.gone.add(m[1])
        return
    if term := re.match(r"[\"“]([^\"”]{2,100})[\"”],? (?:means|shall mean)", heading):
        heading, text = term[1], "\n".join(lines)
    elif not text and len(heading.split()) > 8:  # a rule of one sentence, with no heading
        heading, text = "", heading + "."
    yield from _rule(shelf, m[1], heading, text, path, url)


def _library(shelf: Shelf, base: str, section: dict) -> Iterator[tuple[list[str], Path]]:
    """Every rule in force under one section of a state's rule library, as the
    numbers of the folders it is in and its PDF. The site packs them on request."""
    order = f"{base}/sections/{section['uuid']}/exports"
    made = _json(shelf.fetch(f"{order}?includeNotEffective=false&exportType=ZIP", {}))
    look = 0
    while made["status"] != "COMPLETED":
        if look == 60:
            raise TimeoutError(f"{order} was not ready after {look} looks")
        look += 1
        made = _json(shelf.fetch(f"{order}/{made['uuid']}?look={look}"))
    with zipfile.ZipFile(shelf.fetch(f"{order}/{made['uuid']}/download")) as z, tempfile.TemporaryDirectory() as room:
        for item in z.infolist():
            if item.filename.lower().endswith(".pdf"):
                pdf = Path(room, "rule.pdf")
                pdf.write_bytes(z.read(item))
                yield [part.split(" ")[0] for part in item.filename.split("/")[:-1]], pdf


def idaho(shelf: Shelf) -> Iterator[Rule]:
    listing = "https://adminrules.idaho.gov/wp-json/dfm-document-display/fetch-documents"
    for chapter in _json(shelf.fetch(listing, {"azurePayload": {"documentType": "currentRules"}}))["data"]:
        number = chapter["documentNumber"]
        url = "https://files.dfm.idaho.gov/dfm-admin-website" + quote(chapter["file"])
        if pdf := shelf.get(url):
            path = (Level("title", number.split(".")[0], ""), Level("agency", number.rsplit(".", 1)[0], flat(chapter["agencyName"] or "")),
                    Level("chapter", number, re.sub(r"^[\d.]+\s*[-–—]\s*", "", flat(chapter["documentName"]))))
            yield from idaho_chapter(shelf, layout(pdf), path, url)


def idaho_chapter(shelf: Shelf, page: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    chapter = path[-1].num
    # Running heads and feet, which "layout" leaves in, stand around each page break.
    page = re.sub(r"\n[ \t]*Section \d+[ \t]+Page \d+[ \t]*(?=\n|$)", "\n", page)
    page = re.sub(r"\f\s*IDAHO ADMINISTRATIVE CODE.*\n(?:.*\S.*\n){0,3}", "\f", page)
    entry = r"^\f?[ \t]*(\d{3})\.[ \t]+(?:(?:--|–|-)[ \t]*(\d{3})\.)?"
    # The contents print headings as headings; the rules themselves are in capitals.
    contents = list(re.finditer(entry + r"((?:.*\n)??.*?)\.{5,}[ \t]*\d+[ \t]*$", page, re.M))
    for m in contents:
        if not re.match(r"\W*R\s?e\s?s\s?e\s?r\s?v\s?e\s?d\b", m[3]) and not GONE.match(m[3].strip(" ()")):
            shelf.listed.add(f"{chapter}.{m[1]}")
    names = {flat(m[3]).rstrip(". ").upper(): flat(m[3]).rstrip(". ") for m in contents}
    page = page[contents[-1].end():] if contents else page
    marks = _rising([m for m in re.finditer(entry + r"[ \t]*(?=\S)", page, re.M) if len(m[0]) - len(m[0].lstrip()) < 4], lambda m: int(m[1]))
    for m, after in zip(marks, [*marks[1:], None]):
        body = page[m.end() : after.start() if after else len(page)]
        head, _, rest = body.partition("\n\n")
        head = flat(head)
        # A short section says its heading and its words on one line: "SCOPE. This chapter ...".
        cut = re.match(r"([^a-z]{3,}?)\.\s+(?=\S*\s?\S*[a-z(])(.*)", head)
        heading, first = (cut[1], cut[2]) if cut else (head, "")
        heading = names.get(heading.strip(" ."), heading)
        lines = [re.sub(r"\s*\((?:\d{1,2}-\d{1,2}-\d{2}\)?T?)\)?(?=$|\s)", "", x) for x in paragraphs(rest)]
        text = "\n".join(x for x in ([re.sub(r"\s*\(\d{1,2}-\d{1,2}-\d{2}\)T?$", "", first)] if first else []) + lines if x)
        yield from _rule(shelf, f"{chapter}.{m[1]}", re.sub(r"(?i)\s*\(rule \d+\)|[. ]+$", "", heading.strip()), text, path, url)


def indiana(shelf: Shelf) -> Iterator[Rule]:
    api = "https://drxya2s1hkmtl.cloudfront.net/api"
    year = max(int(e["edition_year"]) for e in _editions(_json(shelf.fetch(f"{api}/adminCodeEditions"))))
    for title in _json(shelf.fetch(f"{api}/adminCodeTree?edition_year={year}&doc_stage=public"))["iar_iac_title_article_list"]:
        for article in title["article"]:
            if re.search(r"\(\s*(?:REPEALED|EXPIRED|VOIDED|TRANSFERRED)\s*\)", article["article_name"], re.I):
                continue
            url = f"{api}/adminCodeArticle?doc_stage=public&edition_year={year}&title_num={title['title_num']}&article_num={article['article_num']}"
            if page := shelf.get(url):
                doc = _json(page)["iar_iac_article_doc"]
                path = (Level("title", title["title_num"], title["title_name"]),
                        Level("article", article["article_num"], tidy_name(re.sub(r"^ARTICLE \S+\s+", "", article["article_name"]))))
                yield from indiana_article(shelf, html.fromstring(doc["doc_html"]), path, f"https://iar.iga.in.gov/code/{year}/{title['title_num']}/{article['article_num']}")


def _editions(found) -> list[dict]:
    return found if isinstance(found, list) else next(v for v in found.values() if isinstance(v, list))


def indiana_article(shelf: Shelf, doc: html.HtmlElement, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    rule: tuple[Level, ...] = ()
    heads = [h for h in doc.iter("h1", "h2", "h3") if h.get("id")]
    for head in heads:
        words = flat(head.text_content())
        if m := re.match(r"Rule (\S+?)\.\s+(.*)", words):
            rule = (Level("rule", m[1], tidy_name(m[2])),)
        if not (m := re.match(r"(\d+ IAC \d+(?:\.\d+)?-\d+(?:\.\d+)?-\d+(?:\.\d+)?)\s*(.*)", words)):
            continue
        body = html.Element("div")
        for el in list(head.itersiblings()):
            if el in heads:
                break
            if not re.match(r"\s*(?:Authority:|Affected:)", el.text_content() or "") and "emphasize" not in (el.get("class") or ""):
                body.append(el)
        lines = [re.sub(r"^Sec\. \S+\s+", "", x) for x in lines_of(body)]
        # The history closes the section: "(Department of Health; 440 IAC 7.5-1-1; filed ...)".
        while lines and re.match(r"\(NOTE: Transferred|\(.*\b(?:filed|IAC .*(?:IR|DIN)|readopted)\b", lines[-1]):
            lines.pop()
        heading = re.sub(r"^T (?=[A-Z])", "", m[2])  # the site marks a temporary rule with a T
        yield from _rule(shelf, m[1], heading, "\n".join(lines), (*path, *rule), f"{url}#{head.get('id')}")


def nebraska(shelf: Shelf) -> Iterator[Rule]:
    api = "https://rules.nebraska.gov/api"
    for title in _json(shelf.fetch(f"{api}/title"))["output"]:
        chapters = _json(shelf.fetch(f"{api}/chapter/GetByTitleId/{title['id']}"))
        for chapter in chapters.get("output") or [] if isinstance(chapters, dict) else chapters:
            part = str(chapter["chapterNumber"] or "").strip() or f"Appendix {chapter['appendixNumber'] or ''}".strip()
            name = flat(chapter["chapterName"] or "")
            path = (Level("title", str(title["titleNumber"]), tidy_name(flat(title["titleName"] or ""))), Level("chapter", part, tidy_name(name)))
            if not flat(html.fromstring(f"<div>{chapter['chapterHtml'] or ''}</div>").text_content()):
                if not GONE.search(name) and name:
                    shelf.unread.append(f"{title['titleNumber']} NAC {part}")
                continue
            yield from nebraska_chapter(shelf, chapter["chapterHtml"], path, f"https://rules.nebraska.gov/rules?titleId={title['id']}")


def nebraska_chapter(shelf: Shelf, page: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    title, chapter = path[0].num, path[1].num
    root = html.fromstring(f"<div>{page}</div>")
    # A section's heading is underlined; its words may follow on the same line.
    named = {flat(p.text_content()): flat(" ".join(u.text_content() for u in p.iter("u"))) for p in root.iter("p")}
    lines = lines_of(root)
    start = re.compile(rf"(?:{re.escape(chapter)}[-.])?(\d{{3}})(?![\d-]|\.\d|\.?[A-Za-z])[.:]?\s*")
    opening = re.compile(r"(?i)nebraska administrative code|title \d+|chapter \w+" + (f"|{re.escape(path[1].name)}" if path[1].name else ""))
    while lines and opening.match(lines[0]) and not start.match(lines[0]):
        lines.pop(0)
    found = list(_in_order(lines, start))
    if not found:
        yield from _rule(shelf, f"{title} NAC {chapter}", path[1].name, "\n".join(lines), path, url)
    for number, line, rest in found:
        first = line[start.match(line).end():]
        heading = start.sub("", named.get(line, ""), count=1).strip(" .")
        if term := re.match(r"[\"“]([^\"”]{2,100})[\"”]", first):  # a definition of its own
            heading = term[1]
        elif heading and len(heading) < 200 and first.startswith(heading):
            first = first[len(heading):].lstrip(" .:")
        else:
            heading = first.strip(" .") if len(first) < 100 and rest else ""
            first = "" if heading else first
        yield from _rule(shelf, f"{title} NAC {chapter}-{number}", tidy_name(heading), "\n".join(x for x in (first, *rest) if x), path, url)


def _in_order(lines: list[str], start: re.Pattern) -> Iterator[tuple[str, str, list[str]]]:
    """The sections of a page: each begins with a line that matches `start`."""
    marks = [(i, m[1]) for i, line in enumerate(lines) if (m := start.match(line))]
    again = next((k for k in range(1, len(marks)) if int(marks[k][1]) <= 1), 0)
    if again > 1 and marks[again - 1][0] - marks[0][0] == again - 1:
        marks = marks[again:]  # what came before, a line for each, was the table of contents
    marks = _rising(marks, lambda mark: int(mark[1]))
    for (i, number), (after, _) in zip(marks, [*marks[1:], (len(lines), "")]):
        yield number, lines[i], lines[i + 1 : after]


def _rising(marks: list, number) -> list:
    """The longest run of marks whose numbers rise. A number that a rule only
    cites, or a figure in a table, falls out of the order and is left alone."""
    best: list[int] = []  # length of the longest run that ends at each mark
    for i, mark in enumerate(marks):
        best.append(1 + max((best[j] for j in range(i) if number(marks[j]) < number(mark)), default=0))
    out: list = []
    for i in range(len(marks) - 1, -1, -1):
        if best[i] == (best[out[-1]] - 1 if out else max(best)) and (not out or number(marks[i]) < number(marks[out[-1]])):
            out.append(i)
    return [marks[i] for i in reversed(out)]


def utah(shelf: Shelf) -> Iterator[Rule]:
    api = "https://adminrules.utah.gov/api"
    agencies = {a["agencyId"]: a["agencyName"] for a in _json(shelf.fetch(f"{api}/agency"))}
    empty, i = 0, 0
    while empty < 60:  # the site has no list of its titles, only their numbers in its own files
        i += 1
        rules = _json(shelf.fetch(f"{api}/titleRules/{i}"))
        empty = 0 if rules else empty + 1
        for rule in rules:
            number = rule["ruleReference"]
            if not rule.get("pdfName"):
                shelf.unread.append(number)
                continue
            file = _json(shelf.fetch(f"{api}/rule/{rule['ruleId']}/file/{quote(rule['pdfName'])}"))["fileContent"]
            with tempfile.NamedTemporaryFile(suffix=".pdf") as pdf:
                pdf.write(base64.b64decode(file))
                pdf.flush()
                page = layout(Path(pdf.name))
            path = (Level("title", number.split("-")[0], agencies.get(rule.get("agencyId"), "")), Level("rule", number, flat(rule["ruleName"])))
            yield from utah_rule(shelf, page, path, f"https://adminrules.utah.gov/public/rule/{number}/Current%20Rules")


def utah_rule(shelf: Shelf, page: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    number = path[-1].num
    page = re.split(r"\n\f?[ \t]*KEY:", page)[0]
    if m := re.match(rf"\s*({re.escape(number.split('-')[0])})\.\s+(.*)", page):
        path = (Level("title", m[1], flat(m[2]).rstrip(".")), path[-1])
    start = re.compile(rf"^\f?[ \t]{{0,3}}({re.escape(number)}-(\d+)[A-Za-z]*)\.[ \t]+(?=\S)", re.M)
    marks = _rising(list(start.finditer(page)), lambda m: (int(m[2]), m[1]))
    for m, after in zip(marks, [*marks[1:], None]):
        section, body = m[1], page[m.end() : after.start() if after else len(page)]
        head, _, rest = body.partition("\n")
        # A long heading runs on to a second line that is not indented.
        while rest and not re.search(r"\.\s*$", head) and re.match(r"\S", rest) and len(head) > 60:
            more, _, rest = rest.partition("\n")
            head += " " + more
        yield from _rule(shelf, section, flat(head).rstrip("."), "\n".join(paragraphs(rest, indented=True)), path, url)
    if not marks:
        shelf.gone.add(number) if re.search(r"(?i)\b(?:reserved|repealed)\b", page[:600]) else shelf.unread.append(number)


def delaware(shelf: Shelf) -> Iterator[Rule]:
    api, site = "https://regulations.delaware.gov/api/AdminCode", "https://regulations.delaware.gov"
    for title in _json(shelf.fetch(f"{api}/titles")):
        link = title["publicSiteRegulationUniqueUrl"]
        top = Level("title", title["titleNumber"], re.sub(r"^Title \d+\s+", "", title["regulationName"]))
        for parents, unit in _units(_json(shelf.fetch(f"{api}/title", {"regulationUrl": link}))["regulatoryUnits"] or []):
            where = unit["publicSiteRegulationUniqueUrl"]
            if unit["isRepealed"] or unit["isLinkUnit"] or not where or not where.startswith(link + "/"):
                continue
            number = where[len(link) + 1:]
            page = shelf.get(f"{api}/regulation", {"regulationUrl": where})
            if not page or not (body := _json(page)["htmlBody"]):
                shelf.unread.append(f"{title['titleNumber']} Del. Admin. Code {number}")
                continue
            path = (top, *(Level("part", p["regulationNumber"] or "", p["regulationName"]) for p in parents), Level("regulation", number, unit["regulationName"]))
            yield from delaware_regulation(shelf, html.fromstring(re.sub(r"(?s)<style.*?</style>", "", body)), path, site + where)


def _units(units: list[dict], parents: tuple[dict, ...] = ()) -> Iterator[tuple[tuple[dict, ...], dict]]:
    for unit in units:
        if unit["hasHtml"] if "hasHtml" in unit else unit["publicSiteRegulationUniqueUrl"]:
            yield parents, unit
        yield from _units(unit.get("units") or [], (*parents, unit))


def delaware_regulation(shelf: Shelf, page: html.HtmlElement, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    stem = f"{path[0].num} Del. Admin. Code {path[-1].num}"
    lines = lines_of(page)
    start = re.compile(r"(\d{1,3})\.0\s+(?=\S)")
    found = list(_in_order(lines, start))
    if not found:
        yield from _rule(shelf, stem, path[-1].name, "\n".join(_dropped_history(lines)), path, url)
    for number, line, rest in found:
        heading, text = start.sub("", line, count=1), "\n".join(_dropped_history(rest))
        if not text and re.search(r"\b(?:shall|must|may|will|is|are|means?|has|have)\b", heading):  # a section of one sentence, without a heading
            heading, text = path[-1].name, heading
        yield from _rule(shelf, f"{stem}-{number}.0", heading, text, path, url)


def _dropped_history(lines: list[str]) -> list[str]:
    return [x for x in lines if not re.fullmatch(r"\d+ DE Reg\. \d+.*\(\d\d/\d\d/\d\d\)", x)]


def florida(shelf: Shelf) -> Iterator[Rule]:
    site = "https://www.flrules.org/gateway/"
    link = lambda page, word: dict.fromkeys(page.xpath(f"//a/@href[contains(., '{word}')]"))  # noqa: E731
    index = tree(shelf.fetch(f"{site}Browse.asp?toc=1"), "cp1252")
    names = {flat(a.text_content()): flat(a.xpath("string(ancestor::td[1]/following-sibling::td[1])")) for a in index.xpath("//a[contains(@href, 'Department.asp?')]")}
    seen: set[str] = set()
    for department in link(index, "Department.asp?"):
        page = tree(shelf.fetch(urljoin(site, department)), "cp1252")
        for division in link(page, "Division.asp?"):
            listing = tree(shelf.fetch(urljoin(site, division)), "cp1252")
            for a in listing.xpath("//a[contains(@href, 'ChapterHome.asp?')]"):
                number = flat(a.text_content())
                home = urljoin(site, a.get("href"))
                if number in seen:  # a chapter can be listed more than once
                    continue
                seen.add(number)
                files = [h for h in tree(shelf.fetch(home), "cp1252").xpath("//a/@href[contains(., 'readFile.asp') and contains(., 'type=4')]")]
                if not files:
                    continue
                name = flat(" ".join(a.xpath("ancestor::td[1]/following-sibling::td[1]//text()")))
                title = number.split("-")[0]
                path = (Level("title", title, names.get(re.match(r"\d*", title)[0], "")), Level("chapter", number, tidy_name(name)))
                if doc := shelf.get(urljoin(site, files[0]).replace(" ", "%20")):
                    yield from florida_chapter(shelf, _word_text(doc), path, home)


def _word_text(path: Path) -> str:
    """The paragraphs of a Word or WordPerfect file, one to a line."""
    if path.read_bytes()[:5] == b"{\\rtf":
        return rich_text(path.read_text("latin-1"))
    if path.read_bytes()[:4] == b"\xffWPC":
        return subprocess.run(["wpd2text", str(path)], capture_output=True, check=True).stdout.decode("utf-8")
    if path.read_bytes()[:2] == b"PK":
        return "\n".join(words for _, words in styled_paragraphs(path))
    return subprocess.run(["antiword", "-w", "0", "-m", "UTF-8.txt", str(path)], capture_output=True, check=True).stdout.decode("utf-8")


RTF = re.compile(r"\\([a-z]+)(-?\d+)? ?|\\'([0-9a-f]{2})|\\(.)|([{}])|([^\\{}\r\n]+)", re.S | re.I)
RTF_ASIDE = {"fonttbl", "colortbl", "stylesheet", "info", "pict", "header", "footer", "headerf", "footerf", "listtable", "listoverridetable", "*"}
RTF_MARKS = {"par": "\n", "line": "\n", "row": "\n", "sect": "\n", "page": "\n", "tab": "\t", "cell": "\t", "emdash": "—", "endash": "–",
             "lquote": "‘", "rquote": "’", "ldblquote": "“", "rdblquote": "”", "bullet": "•"}


def rich_text(source: str) -> str:
    """The words of a Rich Text file, without its tables of fonts and styles."""
    out: list[str] = []
    aside, struck, groups, skip = False, False, [], 0
    for word, number, code, sign, brace, text in RTF.findall(source):
        if brace == "{":
            groups.append((aside, struck))
        elif brace == "}":
            aside, struck = groups.pop() if groups else (False, False)
        elif (word or sign) in RTF_ASIDE:
            aside = True
        elif word in ("strike", "plain"):
            struck = word == "strike" and number != "0"
        elif aside or struck and word not in RTF_MARKS:
            continue
        elif word == "u":
            out.append(chr(int(number) % 65536))
            skip = 1  # a plain letter follows, for programs that can't show this one
        elif skip and (code or text):
            skip = 0
            out.append(text[1:])
        elif code:
            out.append(bytes.fromhex(code).decode("cp1252", "replace"))
        else:
            out.append(RTF_MARKS.get(word, "") or {"~": " ", "_": "-"}.get(sign, sign if sign in "\\{}" else "") or text)
    return "".join(out)


_FLORIDA_DROPPED = re.compile(r"\((?:repealed|trans?ferred)[^)]*\)\s*$", re.I)
_FLORIDA_NOTES = re.compile(r"\n\s*(?:(?:Specific|Rule ?\w*making(?: \w)?) Authority\b|(?:Law Implemented|History)\b\s*[-–—\d])", re.I)


def florida_chapter(shelf: Shelf, page: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    chapter = path[-1].num
    marks = list(re.finditer(rf"^([ \t]*)({re.escape(chapter)}\.\d+)([ \t]+)(.*)$", page, re.M))
    # The chapter's contents come first, set as a table; each rule then opens a paragraph.
    contents = [m for m in marks if "\t" in m[3] and not m[1]]
    # Some lines of the contents are set another way. They stand among the others, and no authority or history follows them.
    ends = dict(zip([m.start() for m in marks], [*[m.start() for m in marks[1:]], len(page)]))
    last = contents[-1].start() if contents else 0
    noted = {m.start(): bool(_FLORIDA_NOTES.search(page[m.end() : ends[m.start()]])) for m in marks}
    final = {m[2]: m.start() for m in marks}
    contents = [m for m in marks if m in contents or not noted[m.start()] and (m.start() < last or m.start() < final[m[2]])]
    dropped = {m[2] for m in contents if _FLORIDA_DROPPED.search(m[4])}
    shelf.listed.update({m[2] for m in contents} - dropped)
    bodies = [m for m in marks if m not in contents] or contents  # a chapter of one rule may have no contents
    for m, after in zip(bodies, [*bodies[1:], None]):
        body = page[m.end() : after.start() if after else len(page)]
        text = _FLORIDA_NOTES.split(body)
        yield from _rule(shelf, m[2], m[4], "\n".join(flat(x) for x in text[0].split("\n") if flat(x)), path, url,
                         gone=m[2] in dropped or bool(_FLORIDA_DROPPED.search(m[4]) or re.search(r"\b(?:Repealed|Trans?ferred)\b", body)))


def michigan(shelf: Shelf) -> Iterator[Rule]:
    site = "https://ars.apps.lara.state.mi.us/AdminCode/"
    for name in tree(shelf.fetch(f"{site}AdminCode")).xpath("//select[@name='Department']/option/@value")[1:]:
        listing = tree(shelf.fetch(f"{site}DeptBureauAdminCode?Department={quote_plus(name)}&Bureau=All"))
        for row in listing.xpath("//table[@id='tblSearch']/tbody/tr[.//a[contains(@href, 'FileName=')]]"):
            title = flat(row.xpath("string(td[2])"))
            url = urljoin(site, row.xpath("string(.//a[contains(@href, 'FileName=')]/@href)")).replace(" ", "%20")
            if (page := shelf.get(url)) and not page.read_bytes()[:1024].lstrip().startswith(b"%PDF"):
                shelf.unread.append(url)  # an error page in place of the file
            elif page:
                yield from michigan_rules(shelf, layout(page), (Level("department", name, ""), Level("rules", title, "")), url)


_MICHIGAN_RULE = re.compile(r"(?m)^\f?[ \t]*(?:R|Rule)[ \t]+(\d+\.\d+[a-z]{0,2}(?:\.\d+[a-z]{0,2})?)\b\.?")
_MICHIGAN_LEAD = re.compile(r"(?m)^\f?[ \t]*Rule[ \t]+\d+[a-z]*(?:\.\d+[a-z]*)?(?:\.|(?=[ \t]+[(A-Z]))")
_MICHIGAN_HISTORY = re.compile(r"(?m)^\f?[ \t]*History:")


def michigan_rules(shelf: Shelf, page: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    page = re.sub(r"(?m)^[ \t]*Courtesy of Michigan Administrative Rules[ \t]*$", "", page)
    page = re.sub(r"\n*(?m:^[ \t]*Page \d+[ \t]*$)\n*\f?", "\n\f", page)
    starts: list[tuple[re.Match, re.Match | None]] = []
    for m in _MICHIGAN_RULE.finditer(page):  # a rule that is only mentioned can stand at the start of a line too
        if not re.match(r"[ \t]+[A-Z\"“\d]|[ \t]*\n\s*(?:[A-Z][a-z]|\"|“)", page[m.end():m.end() + 80]):
            continue
        lead = _MICHIGAN_LEAD.search(page, m.end(), m.end() + 600)
        dropped = re.match(r"\s+(?:Rescinded|Reserved)\b", page[m.end():m.end() + 80])
        if dropped or lead and re.search(r"\n[ \t]*(?:\(\w+\)|History:)", page[m.end():lead.start()]):
            lead = None
        before = page[:m.start()]
        apart = not before.strip() or re.search(r"\n[ \t\f]*\n[ \t\f]*$", before)
        if starts and starts[-1][1] and lead and starts[-1][1].start() == lead.start():
            if apart:
                starts[-1] = (m, lead)
        elif lead or dropped or apart and re.search(r"(?m)^\f?[ \t]*(?:History:|(?:SUB)?PART\b).*\n?[^\n]*$", before.rstrip()[-300:]):
            starts.append((m, lead))
    for (m, lead), after in zip(starts, [*[s[0].start() for s in starts[1:]], len(page)], strict=False):
        body = page[m.end():after]
        if history := _MICHIGAN_HISTORY.search(body):
            body = body[:history.start()]
        if lead and lead.end() <= m.end() + len(body):
            heading, text = body[:lead.start() - m.end()], body[lead.end() - m.end():]
        else:
            first, _, text = body.partition("\n")
            heading = first
        yield from _rule(shelf, m[1], flat(heading), "\n".join(paragraphs(text, indented=True)), path, url)


def west_virginia(shelf: Shelf) -> Iterator[Rule]:
    site = "https://apps.sos.wv.gov/adlaw/csr/"
    series = tree(shelf.fetch(site)).xpath("//select[@id='ddlTitleSeries']/option/@value")
    for title in dict.fromkeys(s.partition("-")[0] for s in series if s[:1].isdigit()):
        for row in tree(shelf.fetch(f"{site}rule.aspx?rule={title}-")).xpath("//tr[td/a[contains(@href, 'ruleview.aspx')]]"):
            agency, number, _, name, status = (flat(c.text_content()) for c in row.xpath("td")[:5])
            if status.endswith("Active") and number.startswith(f"{title}-"):
                view = urljoin(site, row.xpath("string(td/a[contains(@href, 'ruleview.aspx')]/@href)"))
                links = tree(shelf.fetch(view)).xpath("//tr[td[normalize-space()='Final File']]//a/@href")
                files = [urljoin(site, u) for kind in ("WORD", "WP", "PDF") for u in links if f"Format={kind}" in u]
                path = (Level("title", title, tidy_name(agency)), Level("series", number.partition("-")[2].lstrip("0"), name))
                rules: list[Rule] = []
                while files and not rules:
                    if page := shelf.get(files.pop(0)):
                        try:
                            words = layout(page) if page.read_bytes()[:4] == b"%PDF" else _word_text(page)
                            rules = list(west_virginia_series(shelf, words, path, view))
                        except subprocess.CalledProcessError:  # a file that is not what its link says
                            continue
                if not rules and f"{number}-1" not in shelf.gone:
                    shelf.unread.append(view)  # some are only scans of paper
                yield from rules


def west_virginia_series(shelf: Shelf, page: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    ours = f"{path[0].num}-{path[1].num}-"
    page = re.sub(r"[\u2010-\u2012\u00ad]", "-", page)
    # Its section mark may be any sign, or none: old files kept it in a font of their own.
    start = re.compile(rf"(?mi)^\f?[ \t]*(?:[^\w\s]{{1,2}}|Section|Sec\.)?[ \t]*{path[0].num} ?- ?0?{path[1].num} ?- ?(\d+[a-z]?(?:\.\d+[a-z]?)?)\b\.?[ \t]*(.*)$")
    marks = [m for m in start.finditer(page) if len(m[2]) < 300 and not re.match(r"[a-z,;)]", m[2])]  # "... of this rule"
    if not marks and len(page) < 600 and re.search(r"\b(?:repealed|reserved)\b", page, re.I):
        shelf.gone.add(ours + "1")  # a page that only says so
    if not marks and len(page) > 600 and path[1].num[0].isdigit():  # its sections carry no numbers of their own: held whole
        lines = paragraphs(page) if "\f" in page else [flat(x) for x in page.split("\n") if x.strip()]
        yield from _rule(shelf, ours.rstrip("-"), path[1].name, "\n".join(lines), path, url)
    parts = [(m[1], flat(m[2]), page[m.end():after.start() if after else len(page)]) for m, after in zip_longest(marks, marks[1:])]
    # A list of the contents comes first in some files, and a line may begin with a mention: the longest is the rule.
    longest = {number: max(len(body) for n, _, body in parts if n == number) for number, _, _ in parts}
    for number, heading, body in parts:
        if len(body) == longest[number]:
            longest[number] = -1
            lines = paragraphs(body) if "\f" in page else [flat(x) for x in body.split("\n") if x.strip()]
            yield from _rule(shelf, ours + number, heading, "\n".join(lines), path, url)


def arkansas(shelf: Shelf) -> Iterator[Rule]:
    site = "https://codeofarrules.arkansas.gov/"
    names = ("title", "chapter", "subchapter", "part", "subpart")

    def under(kind: str, unit: dict) -> list[dict]:
        ids = "&".join(f"{n}ID={unit.get(f'{n}ID') or ''}" for n in names)
        return _json(shelf.fetch(f"{site}Home/GetRulesTreeViewData?levelType={kind.upper()}&{ids}"))

    def walk(unit: dict, path: tuple[Level, ...], below: tuple[str, ...]) -> Iterator[Rule]:
        for item in under(below[0], unit):
            if item["nodeType"] == "SECTION":
                ids = "&".join(f"{n}={item[k]}" for n, k in (("titleID", "titleID"), ("chapterID", "chapterID"), ("subChapterID", "subchapterID"),
                                                              ("partID", "partID"), ("subPartID", "subpartID"), ("sectionID", "sectionID")))
                url = f"{site}Rules/Rule?levelType=section&{ids}"
                if page := shelf.get(url):
                    yield from arkansas_rule(shelf, tree(page), item, path, url)
            elif item["hasChildren"] and len(below) > 1:  # appendices, which are mostly forms, have none
                yield from walk(item, (*path, Level(below[0], item["nodeNumber"], tidy_name(item["nodeText"]))), below[1:])

    for title in under("title", {}):
        if title["hasChildren"]:
            yield from walk(title, (Level("title", title["nodeNumber"], tidy_name(title["nodeText"])),), (*names[1:], "section"))


def arkansas_rule(shelf: Shelf, page: html.HtmlElement, item: dict, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    number, (heading, _, rest) = item["nodeCitation"], item["nodeText"].strip().partition("\t")  # some headings run on into the text
    lines = lines_of(words[0]) if (words := page.xpath("//div[@id='docxContent']")) else []
    # The page repeats the number and heading, sometimes with the number misprinted.
    if lines and (lines[0].startswith(number) or re.match(rf"\d+ CAR § [\d-]+\.\s*{re.escape(heading[:20])}", lines[0])):
        lines = lines[1:]
    if rest.strip() and not (lines and lines[0].startswith(flat(rest)[:40])):
        lines = [flat(rest), *lines]
    notes = "" if words else flat(" ".join(page.xpath("//*[contains(@class, 'tab-content')]//text()")))
    gone = "[Reserved]" in heading or "was repealed by" in notes
    yield from _rule(shelf, number, flat(heading), "\n".join(lines), path, url, gone)


def _run_in(lines: list[str]) -> tuple[str, str]:
    """A heading that ends in the same line its rule begins."""
    if not lines:
        return "", ""
    m = re.match(r"(.{3,220}?[^\s.]{2,})\.(?:\s+(.*))?$", lines[0])
    heading, first = (m[1], m[2] or "") if m else (lines[0], "")
    return heading, "\n".join(x for x in (first, *lines[1:]) if x)


def _rule(shelf: Shelf, number: str, heading: str, text: str, path: tuple[Level, ...], url: str, gone: bool = False) -> Iterator[Rule]:
    heading = tidy_name(heading.strip(" ."))
    if not text and (gone or GONE.match(heading) or re.search(r"\((?:repealed|reserved|transferred|expired|voided|revoked)\b", heading, re.I)) or GONE.match(text) and len(text) < 300:
        shelf.gone.add(number)
    elif text:
        yield Rule(number, heading, text, path, url)
    else:
        shelf.listed.add(number)  # a heading without its words: reported as missing
