"""The United States Code, all titles, from the House Office of the Law
Revision Counsel (OLRC), the office that publishes it.

One record per section in force, with its subsections in reading order, plus
the federal court rules and reorganization plans printed in the appendices.
Sections OLRC marks repealed, omitted, transferred or renumbered hold no law
and are counted, not loaded."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path
from zipfile import ZipFile

from lxml import etree

from law_engine.fetch import fetch
from law_engine.model import Jurisdiction, LawRecord, Level, Release, Source
from law_engine.xmltext import local, one_line, render

SITE = "https://uscode.house.gov"
_CURRENT = re.compile(r"current through Public Law (\d+)-(\d+) \((\w+ \d+, \d{4})\)((?:, except[^.]*)?)", re.I)
_CONTAINERS = frozenset(
    "title subtitle chapter subchapter part subpart division subdivision article level appendix compiledAct courtRules "
    "reorganizationPlans".split()
)
_UNITS = ("section", "courtRule", "reorganizationPlan")
_LEVELS = frozenset("subsection paragraph subparagraph clause subclause item subitem subsubitem".split())
_BLOCKS = _LEVELS | frozenset("continuation p tr section chapeau quotedContent proviso subheading signature level".split())
# Notes and source credits are editorial or historical, not the section's text.
_SKIP = frozenset("notes note sourceCredit toc footnote".split())
_FED_RULES = {"App": "Fed. R. App. P.", "Civil": "Fed. R. Civ. P.", "Crim": "Fed. R. Crim. P.", "Evid": "Fed. R. Evid."}


def current_release(html: str) -> tuple[str, str, date]:
    """(path, readable currency, date) of the release the site says is current.

    The path lists every public law not yet included: 119-162 except 119-155
    is published as 119/162not155."""
    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    m = _CURRENT.search(text)
    link = re.search(r"releasepoints/us/pl/(\d+)/([\w]+)/xml_uscAll@", html)
    if not m or not link or link[1] != m[1] or not link[2].startswith(m[2]):
        raise ValueError("uscode.house.gov no longer states its current release the way we read it")
    return f"{link[1]}/{link[2]}", m[0][0].upper() + m[0][1:] + ".", datetime.strptime(m[3], "%B %d, %Y").date()


def _num(el: etree._Element) -> str:
    num = el.find("{*}num")
    return "" if num is None else (num.get("value") or one_line(num)).strip()


def _heading(el: etree._Element) -> str:
    return one_line(el.find("{*}heading"), _SKIP).rstrip("—").strip()


class USCode:
    def __init__(self, root: Path) -> None:
        page = fetch(f"{SITE}/download.html", root / "download.html", fresh=True).read_text("utf-8")
        path, currency, day = current_release(page)
        congress, law = path.split("/")
        name = f"xml_uscAll@{congress}-{law}.zip"
        self.zip = fetch(f"{SITE}/download/releasepoints/us/pl/{path}/{name}", root / name)
        self.skipped: Counter[str] = Counter()
        self.release = Release(
            source=Source(
                id=f"uscode-{congress}-{law}", name="United States Code",
                publisher="Office of the Law Revision Counsel, U.S. House of Representatives",
                is_official=True, url=f"{SITE}/", license="Public domain (U.S. government work)", attribution=None,
                retrieved_on=day, currency_note=currency,
            ),
            jurisdiction=Jurisdiction("US", "United States", "federal"),
            corpus="statutes", scope="usc:", expected_sections=None, title_form="{} U.S.C.",
        )

    def records(self) -> Iterator[LawRecord]:
        seen: Counter[str] = Counter()
        expected = 0
        with ZipFile(self.zip) as zf:
            for name in sorted(n for n in zf.namelist() if n.endswith(".xml")):
                with zf.open(name) as fh:
                    root = etree.parse(fh, etree.XMLParser(huge_tree=True, resolve_entities=False)).getroot()
                for el in root.iter(*(f"{{*}}{u}" for u in _UNITS)):
                    status = el.get("status")
                    if any(local(a) in ("quotedContent", "note", "notes", *_UNITS) for a in el.iterancestors()):
                        continue  # quoted from another act, not a section of the Code
                    if status in ("repealed", "omitted", "transferred", "renumbered", "reserved", "vacant"):
                        self.skipped[status] += 1
                        continue
                    record = _record(el, re.sub(r"\D*(\d+)(a?)\.xml", lambda m: str(int(m[1])) + m[2].upper(), name, flags=re.I), seen)
                    if record is None:
                        self.skipped["heading only"] += 1
                        continue
                    expected += 1
                    yield record
        self.release.expected_sections = expected


def _record(el: etree._Element, title: str, seen: Counter[str]) -> LawRecord | None:
    kind, number, heading = local(el), _num(el), _heading(el)
    body = _body(el)
    if not body:
        return None
    raw_id = el.get("identifier") or f"/us/usc/t{title}/{kind}{number}"
    seen[raw_id] += 1
    identifier = f"usc:{raw_id}" + (f"#{seen[raw_id]}" if seen[raw_id] > 1 else "")
    path = tuple(
        Level(local(a), _num(a), _heading(a))
        for a in reversed(list(el.iterancestors())) if local(a) in _CONTAINERS and (_num(a) or _heading(a))
    )
    plain_title, appendix = (title[:-1], True) if title.endswith("A") else (title, False)
    url = f"{SITE}/"
    if kind == "courtRule":
        number = re.sub(r"^Rule\s+|\.$", "", number)
        book = "Fed. R. Bankr. P." if plain_title == "11" else _FED_RULES.get((raw_id.split("/courtRules/") + [""])[1].split("/")[0])
        citation = f"{book} {number}" if book else f"{plain_title} U.S.C. App. Rule {number}"
    elif kind == "reorganizationPlan":
        citation = f"5 U.S.C. App. Reorg. Plan {number or raw_id.rsplit('/', 2)[-1]}"
        year = re.search(r"/reorgPlan/(\d{4})/(\w+)", raw_id)
        if year:
            citation = f"5 U.S.C. App. Reorg. Plan No. {year[2]} of {year[1]}"
    else:
        citation = f"{plain_title} U.S.C.{' App.' if appendix else ''} § {number}"
        page = raw_id.replace("–", "-")  # the site's own addresses use a plain hyphen
        if re.fullmatch(r"/us/usc/t\d+/s[\w-]+", page):
            url = SITE + page
    return LawRecord(
        identifier=identifier, citation=citation, section_number=number, heading=heading or None, text=body,
        path=path, source_url=url, raw_format="uslm_xml",
    )


def _body(el: etree._Element) -> str:
    parts = [
        render(child, blocks=_BLOCKS, skip=_SKIP, images="[Image: see the official page]")
        for child in el if local(child) not in ("num", "heading") and local(child) not in _SKIP
    ]
    return "\n".join(p for p in parts if p)
