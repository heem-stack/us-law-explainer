"""The Code of Federal Regulations, all titles, from the official eCFR API
(Office of the Federal Register and Government Publishing Office).

Reads sections wherever they sit (the older parser lost the 48,000 inside
subject groups), appendices, tables, examples and notes. What we load is then
compared with eCFR's separate structure listing, so the coverage figure comes
from the government's own table of contents and not from our parser."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from urllib.parse import quote

from lxml import etree

from law_engine.fetch import fetch
from law_engine.model import Jurisdiction, LawRecord, Level, Release, Source
from law_engine.xmltext import one_line, render

API = "https://www.ecfr.gov/api/versioner/v1"
_KINDS = {"DIV1": "title", "DIV2": "subtitle", "DIV3": "chapter", "DIV4": "subchapter", "DIV5": "part",
          "DIV6": "subpart", "DIV7": "subject_group"}
_INLINE = frozenset("I E B SU sup sub em strong AC FR a A span br FTREF PT STARS TD TH td th img".split())
# Publication history and authority lines are about the text, not part of it.
_SKIP = frozenset("CITA SECAUTH PARAUTH AUTH SOURCE EDNOTE EFFDNOT APPRO CFRTOC".split())
_LOOSE = ("P", "FP", "EXTRACT", "FP-1", "FP-2", "HD1", "HD2", "HD3", "NOTE", "DIV", "TABLE")


def _blocks(root: etree._Element) -> frozenset[str]:
    return frozenset(e.tag for e in root.iter() if isinstance(e.tag, str)) - _INLINE


def _split_head(head: str, number: str) -> str:
    """'§ 1.5   Scope.' -> 'Scope.'; 'PART 40—GRANTS' -> 'GRANTS'."""
    head = re.sub(r"^§+\s*", "", head)
    if number and head.startswith(number):
        head = head[len(number):]
    else:
        head = re.sub(r"^(?:SUB)?(?:TITLE|CHAPTER|PART)\s+[\w.\-]+\s*[—–-]+\s*", "", head, flags=re.I)
    return head.strip(" —–-")


class ECFR:
    def __init__(self, root: Path) -> None:
        listing = json.loads(fetch(f"{API}/titles.json", root / "titles.json", fresh=True).read_text("utf-8"))
        self.titles = [t for t in listing["titles"] if not t["reserved"]]
        self.root = root
        self.missing: list[str] = []  # in eCFR's own listing, absent from what we read
        self.skipped: Counter[str] = Counter()
        day = min(date.fromisoformat(t["up_to_date_as_of"]) for t in self.titles)
        self.release = Release(
            source=Source(
                id=f"ecfr-{day}", name="Electronic Code of Federal Regulations (eCFR)",
                publisher="Office of the Federal Register and U.S. Government Publishing Office",
                is_official=True, url="https://www.ecfr.gov/", license="Public domain (U.S. government work)",
                attribution=None, retrieved_on=day,
                currency_note=f"Up to date as of {day:%B} {day.day}, {day.year}. The eCFR is continuously updated; "
                              "the annual printed CFR is the official legal edition.",
            ),
            jurisdiction=Jurisdiction("US", "United States", "federal"),
            corpus="regulations", scope="cfr:", expected_sections=None, title_form="{} C.F.R.",
        )

    def _file(self, title: dict, kind: str) -> Path:
        n, day, suffix = title["number"], title["up_to_date_as_of"], "xml" if kind == "full" else "json"
        return fetch(f"{API}/{kind}/{day}/title-{n}.{suffix}", self.root / f"{kind}-{n}-{day}.{suffix}",
                     accept=f"application/{suffix}")

    def records(self) -> Iterator[LawRecord]:
        expected = 0
        for title in self.titles:
            listed = Counter(_listed(json.loads(self._file(title, "structure").read_text("utf-8"))))
            root = etree.parse(str(self._file(title, "full")), etree.XMLParser(huge_tree=True, resolve_entities=False)).getroot()
            read: Counter[tuple[str, str]] = Counter()
            seen: Counter[str] = Counter()
            for el in root.iter("DIV2", "DIV3", "DIV4", "DIV5", "DIV6", "DIV7", "DIV8", "DIV9"):
                number = " ".join((el.get("N") or "").split())
                if el.tag in ("DIV8", "DIV9"):
                    read["section" if el.tag == "DIV8" else "appendix", _key(number)] += 1
                elif not any(c.tag in _LOOSE for c in el):
                    continue
                record = _record(el, title["number"], number, seen)
                if record is None:
                    head = one_line(el.find("HEAD"))
                    self.skipped["reserved" if "reserved" in head.lower() else "heading only"] += 1
                    continue
                expected += 1
                yield record
            for (kind, number), n in (listed - read).items():
                expected += n
                self.missing.append(f"{title['number']} CFR {kind} {number}")
        self.release.expected_sections = expected


def _key(number: str) -> str:
    return re.sub(r"[^\w.-]+", " ", number).strip().lower()


def _listed(node: dict) -> Iterator[tuple[str, str]]:
    if node["type"] in ("section", "appendix"):
        yield node["type"], _key(node["identifier"])
    for child in node.get("children") or ():
        yield from _listed(child)


def _record(el: etree._Element, title: int, number: str, seen: Counter[str]) -> LawRecord | None:
    blocks = _blocks(el)
    divs = {f"DIV{n}" for n in range(1, 10)}
    body = "\n".join(
        text for child in el if isinstance(child.tag, str) and child.tag != "HEAD" and child.tag not in divs | _SKIP
        if (text := render(child, blocks=blocks, skip=_SKIP, images="[Image: see the official page]"))
    )
    if not body:
        return None
    head = one_line(el.find("HEAD"))
    ancestors = [a for a in reversed(list(el.iterancestors())) if a.tag in _KINDS]
    if el.tag not in ("DIV8", "DIV9"):
        ancestors.append(el)
    path = []
    for a in ancestors:
        n = " ".join((a.get("N") or "").split())
        name = _split_head(one_line(a.find("HEAD")), n)
        path.append(Level(_KINDS[a.tag], "" if a.tag == "DIV7" else str(title) if a.tag == "DIV1" else n, name))
    part = next((a.get("N") for a in ancestors if a.tag == "DIV5"), None)
    base = f"https://www.ecfr.gov/current/title-{title}"
    if el.tag == "DIV8":
        kind, citation, heading = "section", f"{title} C.F.R. § {number}", _split_head(head, number)
        section_number, url = number, f"{base}/section-{quote(number)}"
    elif el.tag == "DIV9":
        kind, citation = "appendix", f"{title} C.F.R. {number}" + ("" if "part" in number.lower() or not part else f" (Part {part})")
        heading, section_number = re.sub(rf"^{re.escape(number)}\s*[—–-]*\s*", "", head), number
        url = f"{base}/part-{part}/appendix-{quote(number)}" if part else base
    else:
        kind = "text"
        label = path[-1].label or path[-1].name
        citation = f"{title} C.F.R. " + (f"Part {part}, " if part and el.tag != "DIV5" else "") + f"{label} (text not in a section)"
        heading, section_number, url = path[-1].name, "", f"{base}/part-{part}" if part else base
    key = f"cfr:{title}/{part or ''}/{kind}-{number}"
    seen[key] += 1
    if seen[key] > 1:
        key += f"#{seen[key]}"
    return LawRecord(
        identifier=key, citation=citation, section_number=section_number or None, heading=heading or None, text=body,
        path=tuple(path), source_url=url, raw_format="ecfr_xml",
    )
