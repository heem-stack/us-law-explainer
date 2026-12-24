"""Parser for GovInfo's Federal Register bulk XML (docs/mvp-tech-spec.md §2, §7).

A day's FR file is a `<FEDREG>` containing `<RULES>`, `<PRORULES>`, and
`<NOTICES>` sections, each holding `<RULE>`/`<PRORULE>`/`<NOTICE>` documents.
Unlike USLM/eCFR, these documents are not themselves codified statute text —
they are the *amending instruments* (final rules, proposed rules, notices)
that eCFR ingestion later folds into the CFR. We still normalize them into
the common IR as their own code_node/statute_version pair, with `node_type`
set to the specific document type (`final_rule`/`proposed_rule`/`notice`,
from `DOCUMENT_TAGS`) rather than one generic label, so a reader can tell
them apart without re-parsing the source. The `<CFR>` element (e.g. "14 CFR
Part 39" — the part this document amends) is carried through as
`IRCodeNode.amends_citation` for a future citation graph stage to pick up;
`schema_writer` does not yet write it anywhere (the documented schema's
`citation_edge` table is the real destination — see README's follow-up list).

`effective_date` on each statute_version is the Federal Register *issue*
(publication) date, not necessarily the regulation's own stated real-world
effective date (visible only as free-text prose in `<EFFDATE>`, e.g. "This
AD is effective February 6, 2026." — phrasing varies enough across final
rules, proposed rules, and notices that parsing it reliably is out of scope
here; getting it wrong would be worse than the current, honest proxy). This
matches how USLM/eCFR use `effective_date` in this pipeline: the date the
record was current as of, not a legally authoritative effective date.
"""

from __future__ import annotations

from datetime import date

from lxml import etree

from federal_ingestion.common.hashing import source_hash
from federal_ingestion.common.ir import IRCodeNode, IRDocument, IRStatuteVersion

DOCUMENT_TAGS = {"RULE": "final_rule", "PRORULE": "proposed_rule", "NOTICE": "notice"}


def _text(el: etree._Element | None) -> str:
    if el is None:
        return ""
    return "".join(el.itertext()).strip()


def _body_text(doc_el: etree._Element) -> str:
    parts: list[str] = []
    for section_name in ("PREAMB", "SUPLINF"):
        section_el = doc_el.find(section_name)
        if section_el is None:
            continue
        for p in section_el.iter("P"):
            text = "".join(p.itertext()).strip()
            if text:
                parts.append(text)
    return "\n\n".join(parts)


def parse_federal_register_day(xml_bytes: bytes, *, issue_date: date | None = None) -> IRDocument:
    root = etree.fromstring(xml_bytes)

    if root.tag != "FEDREG":
        # Fails loudly instead of silently walking an unrelated document and
        # returning an empty IRDocument for what looked like a successful parse.
        raise ValueError(f"Expected a <FEDREG> root, got <{root.tag}> -- is this a GovInfo FR daily XML file?")

    if issue_date is None:
        date_el = root.find("DATE")
        issue_date = _parse_fr_date(date_el.text) if date_el is not None and date_el.text else date.today()

    volume = _text(root.find("VOL")) or None
    number = _text(root.find("NO")) or None

    nodes: list[IRCodeNode] = []
    versions: list[IRStatuteVersion] = []

    doc_sort = 0
    for tag, node_type in DOCUMENT_TAGS.items():
        for doc_el in root.iter(tag):
            preamb = doc_el.find("PREAMB")
            if preamb is None:
                continue

            agency = _text(preamb.find("AGENCY"))
            subject = _text(preamb.find("SUBJECT"))
            cfr_citation = _text(preamb.find("CFR"))
            docket = _text(preamb.find("DEPDOC"))

            identifier = f"/us/fedreg/{volume}/{number}/{tag.lower()}/{doc_sort}"
            citation_bits = [f"{volume} FR" if volume else "FR"]
            if docket:
                citation_bits.append(docket)
            citation = " ".join(citation_bits)

            nodes.append(
                IRCodeNode(
                    identifier=identifier,
                    parent_identifier=None,
                    node_type=node_type,
                    citation=citation,
                    heading=subject or agency or None,
                    sort_order=doc_sort,
                    source_url=None,
                    amends_citation=cfr_citation or None,
                )
            )

            raw_text = _body_text(doc_el)
            if raw_text:
                versions.append(
                    IRStatuteVersion(
                        code_node_identifier=identifier,
                        effective_date=issue_date,
                        status="active",
                        raw_text=raw_text,
                        raw_format="govinfo_xml",
                        source_hash=source_hash(raw_text),
                    )
                )

            doc_sort += 1

    return IRDocument(nodes=nodes, statute_versions=versions)


_MONTHS = {
    "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
    "July": 7, "August": 8, "September": 9, "October": 10, "November": 11, "December": 12,
}


def _parse_fr_date(text: str) -> date:
    # e.g. "Friday, January 2, 2026"
    _, month_day_year = text.split(", ", 1)
    month_name, rest = month_day_year.split(" ", 1)
    day_str, year_str = rest.split(", ")
    return date(int(year_str), _MONTHS[month_name], int(day_str))
