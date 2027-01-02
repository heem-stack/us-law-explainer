"""Regulations of Illinois, New Mexico and Texas. state_regulations.py lists them."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from urllib.parse import quote, urljoin

from lxml import html

from law_engine.model import Level
from law_engine.sources.constitution_text import html_lines
from law_engine.sources.regulation_sites import _rule
from law_engine.sources.regulation_text import Rule, Shelf, flat, join_marks, tidy_name, tree


def illinois(shelf: Shelf) -> Iterator[Rule]:
    """One file for each section, in the repository that the state keeps for programs."""
    index = "https://ftp.ilga.gov/JCAR/AdminCode/"
    for folder in tree(shelf.fetch(index)).xpath("//a/@href"):
        if re.search(r"/\d{3}/$", folder):
            for link in tree(shelf.fetch(urljoin(index, folder))).xpath("//a/@href"):
                if link.endswith("R.html") and (page := shelf.get(url := urljoin(index, link))):
                    yield from illinois_section(shelf, tree(page, "cp1252"), url)


def illinois_section(shelf: Shelf, page: html.HtmlElement, url: str) -> Iterator[Rule]:
    heads = page.xpath("//div[@class='heading'][contains(., 'TITLE')]")
    above = html_lines(html.tostring(heads[0], encoding="utf-8"), "/*") if heads else []
    path, label = [], ""
    for line in above:
        if m := re.match(r"(TITLE|CHAPTER|SUBCHAPTER|PART) (\d+|[A-Za-z]+)\b:?\s*(.*)", line) or re.match(r"(PART) (\d+)(.*)", line):
            path.append(Level(m[1].lower(), m[2], tidy_name(m[3])))
        elif line.startswith("SECTION "):
            label = line.removeprefix("SECTION ")
    if not (path and label):
        shelf.unread.append(url)
        return
    for head in page.xpath("//div[@class='heading']"):
        head.drop_tree()
    for row in page.xpath("//tr[not(.//table)][count(*) > 1]"):  # one line for each row of a table
        cells = [words for cell in row if (words := flat(cell.text_content()))]
        for cell in row[1:]:
            row.remove(cell)
        for child in row[0]:
            row[0].remove(child)
        row[0].text = (" " if cells and re.fullmatch(r"\(?\w{1,4}[.)]", cells[0]) else " | ").join(cells[:2]) + "".join(f" | {c}" for c in cells[2:])
    lines = join_marks(html_lines(html.tostring(page, encoding="utf-8"), "//body"))
    yield from illinois_text(shelf, lines, label, tuple(path), url)


def illinois_text(shelf: Shelf, lines: list[str], label: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    m = re.match(r"(\d+\.(?:\d+[a-z]?|(?:APPENDIX|TABLE|ILLUSTRATION|EXHIBIT)\s+\S+(?:\s+(?:TABLE|ILLUSTRATION|EXHIBIT)\s+\S+)?))\s*(.*)", label)
    if not m:
        shelf.unread.append(url)
        return
    number = f"{path[0].num} Ill. Adm. Code {re.sub('[A-Z]{5,}', lambda w: w[0].capitalize(), m[1])}"
    heading, section = m[2], re.match(r"\d+(?:\.\d+[a-z]?)?", m[1])[0]
    while lines and re.match(rf"Section {re.escape(section)}(?![\w(]|\.\d)", lines[0]):  # the heading once more, or that of a part of the appendix
        if part := re.match(rf"Section {re.escape(section)}\.?(ILLUSTRATION|EXHIBIT|TABLE)\s+(\S+)\s*(.*)", lines[0]):
            if (name := f"{part[1].capitalize()} {part[2]}") not in number:
                number, heading = f"{number}.{name}", part[3] or heading
        del lines[0]
    if re.search(r"\((?:Repealed|Renumbered|Recodified|Reserved)\)", heading, re.I) or (lines and lines[0].startswith("(Source: Repealed")):
        shelf.gone.add(number)
        return
    if all(x.startswith(("(Source:", "(Referenced in")) for x in lines):  # no words: a picture of a chart or a form
        shelf.unread.append(url)
        return
    yield from _rule(shelf, number, heading, "\n".join(lines), path, url)


_NM_FILES = "https://prod-rf-lambda.rtssaas.com/"
_NM_RULE = re.compile(r"(\d+\.\d+\.\d+\.\d+)\b(?!\s*(?:NMAC|through|to|and|or)\b)[.,]?\s*(.*)")


def new_mexico(shelf: Shelf) -> Iterator[Rule]:
    """Title pages on the state's site show folders of files, one for each part, that its records service keeps."""
    index = "https://www.srca.nm.gov/nmac-home/nmac-titles/"
    titles = dict.fromkeys(a for a in tree(shelf.fetch(index)).xpath("//a/@href") if re.search(r"/nmac-titles/title-\d+", a))
    for url in titles:
        table = tree(shelf.fetch(url)).xpath("//div[@data-folder-id and @data-widget-id]")[0]
        account, root, widget = table.get("data-account-guid"), table.get("data-folder-id"), table.get("data-widget-id")

        def folder(key: str) -> dict:
            page = shelf.fetch(f"{_NM_FILES}GetWidgetFiles?widgetId={widget}&folderId={key}&rootFolderId={root}&accountGUID={account}&authTokenGUID=")  # noqa: B023
            return json.loads(page.read_text("utf-8"))["data"]

        top = folder(root)
        title = _named(top["rootFolderInfo"]["name"], "title")
        for chapter in top["folders"]:
            path = (title, _named(chapter["title"] or chapter["name"], "chapter"))
            for file in folder(chapter["folderId"])["files"]:
                name = file["metadata"].get("5") or ""
                if file["type"] == "html" and not re.search(r"\[(?:repealed|reserved)[^\]]*\]\s*$", name, re.I):
                    url = f"{_NM_FILES}PublicFiles/{account}/{file['fileId']}/{quote(file['name'])}"
                    part = ".".join(x.lstrip("0") or "0" for x in file["name"].removesuffix(".html").split("."))
                    if page := shelf.get(url):
                        yield from new_mexico_part(shelf, html_lines(page.read_bytes()), part, (*path, Level("part", part.rpartition(".")[2], name)), url)


def _named(text: str, kind: str) -> Level:
    m = re.match(r"\w+ 0*(\d+)\s*[–—-]\s*(.*)", flat(text))
    return Level(kind, m[1], m[2])


def new_mexico_part(shelf: Shelf, lines: list[str], part: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    rules: list[tuple[str, str, list[str]]] = []
    for line in lines:
        m = _NM_RULE.match(line)
        if re.match(r"HISTORY OF\b.*NMAC|History of Repealed Material|Pre[- ]NMAC History", line, re.I):
            break
        if m and re.match(r"[–-].*\[RESERVED", m[2], re.I):  # "1.21.2.10 - 1.21.2.100 [RESERVED]"
            rules.append(("", "", []))
        elif m and m[1].startswith(part + ".") and not re.match(r"[a-z;)]", m[2]):
            rules.append((m[1], m[2], []))
        elif rules:
            rules[-1][2].append(line)
    if not rules:
        (shelf.gone.add if any(re.search(r"\b(repealed|reserved|recompiled)\b", x, re.I) for x in lines) else shelf.unread.append)(url)
    for number, first, body in rules:
        if not number:
            continue
        cut = re.match(r"([^a-z:]{3,}?|.{3,200}?)(?::|\.(?=\s|$))\s*(.*)", first)  # "SCOPE: This rule ..."
        heading, rest = (cut[1], cut[2]) if cut else (first, "")
        body = [x for x in ([rest] if rest else []) + body if not re.match(rf"\[{re.escape(number)} NMAC", x)]
        yield from _rule(shelf, number, heading, "\n".join(join_marks(body)), path, url)


_TX = "https://texas-sos.appianportalsgov.com/rules-and-meetings"
# The state's viewer is a page that asks for its content in this form.
TEXAS_HEADERS = {"Accept": "application/vnd.appian.tv.ui+json", "X-Client-Mode": "PORTALS", "X-Appian-Ui-State": "stateful",
                 "X-Appian-Features": "7ffceebc", "X-Appian-Features-Extended": "1ffff7797ffdbff7f49dc1fffceebc"}
_TX_LEVELS = ("title", "part", "chapter", "subchapter", "division")


def texas(shelf: Shelf) -> Iterator[Rule]:
    def under(path: tuple[Level, ...]) -> Iterator[Rule]:
        below = _TX_LEVELS[_TX_LEVELS.index(path[-1].kind) + 1 :] if path else _TX_LEVELS[:1]
        where = "".join(f"&{level.kind}={quote(level.num)}" for level in path)
        words = list(_shown(json.loads(shelf.fetch(f"{_TX}/_/ui?interface=VIEW_TAC{where}").read_text("utf-8"))["ui"]))
        for i, (kind, word) in enumerate(words):
            unit = re.fullmatch(r"([A-Z]+) (\S+)", word)
            if unit and (level := unit[1].lower()) in below and kind == "text":
                name = next((w for k, w in words[i + 1 :] if k == "text"), "")
                yield from under((*path, Level(level, unit[2], tidy_name(name))))
            elif kind == "text" and word.startswith("§") and i + 1 < len(words) and words[i + 1][0] == "link":
                record = re.search(r"recordId=(\d+)", words[i + 1][1])[1]
                number = f"{path[0].num} Tex. Admin. Code {word.replace('§', '§ ', 1)}"
                shelf.listed.add(number)
                if page := shelf.get(f"{_TX}/_/ui?interface=VIEW_TAC_SUMMARY&recordId={record}"):
                    heading = next((w for k, w in words[i + 2 :] if k == "text"), "")
                    yield from texas_rule(shelf, json.loads(page.read_text("utf-8")), number, heading, path, f"{_TX}?interface=VIEW_TAC_SUMMARY&recordId={record}")

    yield from under(())


def _shown(node: object) -> Iterator[tuple[str, str]]:
    """What the viewer would show, in order: words, links and passages of the law."""
    if isinstance(node, list):
        for item in node:
            yield from _shown(item)
    elif isinstance(node, dict):
        if isinstance(words := node.get("#v"), str) and words.strip():
            yield "text", flat(words)
        if node.get("#t") == "SafeLink" and node.get("uri"):
            yield "link", node["uri"]
        for key, value in node.items():
            if key == "richText" and isinstance(value, str):
                yield "law", value
            elif isinstance(value, str) and '"richText"' in value:  # a page within the page
                yield from _shown(json.loads(value))
            else:
                yield from _shown(value)


def texas_rule(shelf: Shelf, page: dict, number: str, heading: str, path: tuple[Level, ...], url: str) -> Iterator[Rule]:
    lines = []
    for kind, law in _shown(page["ui"]):
        if kind == "law" and law.strip():
            lines += html_lines(f"<div>{law}</div>".encode(), "/*")
    lines = [x for x in join_marks(lines) if not x.startswith("Source Note:")]
    yield from _rule(shelf, number, heading, "\n".join(lines), path, url)
