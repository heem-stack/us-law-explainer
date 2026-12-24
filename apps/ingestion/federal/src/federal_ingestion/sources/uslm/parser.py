"""Parser for USLM (United States Legislative Markup) XML, OLRC's schema for
the U.S. Code (docs/mvp-tech-spec.md §2, §7).

USLM nests structural elements — title > subtitle > chapter > subchapter >
part > subpart > section > subsection > paragraph > subparagraph > clause >
subclause > item > subitem — each carrying an `identifier` attribute that is
a stable path (e.g. "/us/usc/t1/ch1/s1") and, at whichever level actually
carries text, a `<content>` element. Which level that is varies: most
sections hold their text directly, but a section can instead nest
`<subsection>`/`<paragraph>`/etc. elements that each carry their own
`<content>` (e.g. 1 U.S.C. §§ 7-8 nest one level into `<subsection>`; 18
U.S.C. § 1001 nests two levels into `<subsection><paragraph>`) — so this
walks the whole tree and emits an `IRStatuteVersion` for *any* node that has
its own text, not just `section` tags.

A node with nested children can *also* carry its own text around them: a
`<chapeau>` (lead-in, e.g. "whoever ... knowingly and willfully—" before a
list of paragraphs) and/or a `<continuation>` (closing clause after the
list, e.g. "...shall be fined ... or both."). Both are captured as part of
that node's own `raw_text`, separate from each child's own version, so nothing
is lost and nothing is duplicated across versions.

Effective date: USLM does not stamp each section with its own effective
date. We use the release point's `dcterms:created` timestamp (the date OLRC
assembled this XML file) as an approximation of "as of" currency; a more
precise per-section effective date would require cross-referencing the
amending Public Law, which is out of scope for this pass.
"""

from __future__ import annotations

from datetime import date

from lxml import etree

from federal_ingestion.common.hashing import source_hash
from federal_ingestion.common.ir import IRCodeNode, IRDocument, IRStatuteVersion

USLM_NS = "http://xml.house.gov/schemas/uslm/1.0"
DCTERMS_NS = "http://purl.org/dc/terms/"

STRUCTURAL_TAGS = {
    "title", "subtitle", "chapter", "subchapter", "part", "subpart", "section", "subsection",
    "paragraph", "subparagraph", "clause", "subclause", "item", "subitem",
}

# Levels below "section" that U.S. legal citation convention nests as a
# parenthetical off the parent's own citation, e.g. "18 U.S.C. § 1001(a)(1)".
PARENTHETICAL_LEVELS = {"subsection", "paragraph", "subparagraph", "clause", "subclause", "item", "subitem"}

# Elements that can appear as a *direct* child of a structural node and carry
# that node's own text — in document order, since a chapeau precedes and a
# continuation follows the node's nested children.
TEXT_BEARING_TAGS = ("chapeau", "content", "continuation")


def _qn(tag: str) -> str:
    return f"{{{USLM_NS}}}{tag}"


def _local_name(el: etree._Element) -> str:
    return etree.QName(el).localname


def _num_value(el: etree._Element) -> str | None:
    num_el = el.find(_qn("num"))
    if num_el is None:
        return None
    return num_el.get("value") or ("".join(num_el.itertext()).strip() or None)


def _heading_text(el: etree._Element) -> str | None:
    heading_el = el.find(_qn("heading"))
    if heading_el is None:
        return None
    text = "".join(heading_el.itertext()).strip()
    return text or None


def _own_text(el: etree._Element) -> str:
    """A node's own text: its `<chapeau>`, `<content>`, and `<continuation>`
    direct children (whichever are present), in document order — this is
    the node's text *excluding* any nested structural children's own text,
    so a parent and its children never duplicate each other's raw_text."""
    parts: list[str] = []
    for child in el:
        if _local_name(child) not in TEXT_BEARING_TAGS:
            continue
        fragment = " ".join(t.strip() for t in child.itertext() if t.strip())
        if fragment:
            parts.append(fragment)
    return "\n".join(parts)


def _effective_date(root: etree._Element) -> date:
    meta = root.find(_qn("meta"))
    created = meta.findtext(f"{{{DCTERMS_NS}}}created") if meta is not None else None
    if created:
        return date.fromisoformat(created[:10])
    return date.today()


def parse_uslm(xml_bytes: bytes) -> IRDocument:
    root = etree.fromstring(xml_bytes)
    effective_date = _effective_date(root)
    main = root.find(_qn("main"))
    if main is None:
        raise ValueError("USLM document has no <main> element")

    nodes: list[IRCodeNode] = []
    versions: list[IRStatuteVersion] = []

    def walk(
        el: etree._Element,
        parent_identifier: str | None,
        title_num: str | None,
        parent_citation: str | None,
        sort_order: int,
    ) -> None:
        tag = _local_name(el)
        if tag not in STRUCTURAL_TAGS:
            return

        identifier = el.get("identifier")
        if identifier is None:
            return

        num_value = _num_value(el)
        heading = _heading_text(el)

        if tag == "title":
            title_num = num_value
            citation = f"{num_value} U.S.C." if num_value else "U.S.C."
        elif tag == "section":
            citation = f"{title_num} U.S.C. § {num_value}" if num_value else f"{title_num} U.S.C."
        elif tag in PARENTHETICAL_LEVELS and num_value:
            citation = f"{parent_citation}({num_value})"
        elif num_value:
            citation = f"{title_num} U.S.C. ch. {num_value}" if tag == "chapter" else f"{title_num} U.S.C. {tag} {num_value}"
        else:
            citation = f"{title_num} U.S.C."

        nodes.append(
            IRCodeNode(
                identifier=identifier,
                parent_identifier=parent_identifier,
                node_type=tag,
                citation=citation,
                heading=heading,
                sort_order=sort_order,
                source_url=f"https://uscode.house.gov/view.xhtml?req={identifier}",
            )
        )

        # Text lives wherever a node has a direct chapeau/content/continuation
        # child — usually the section itself, but sometimes pushed down into
        # nested subsections/paragraphs/etc. (see module docstring) — so
        # check every structural node, not just tag == "section".
        raw_text = _own_text(el)
        if raw_text:
            versions.append(
                IRStatuteVersion(
                    code_node_identifier=identifier,
                    effective_date=effective_date,
                    status="active",
                    raw_text=raw_text,
                    raw_format="uslm_xml",
                    source_hash=source_hash(raw_text),
                )
            )

        child_sort = 0
        for child in el:
            if _local_name(child) in STRUCTURAL_TAGS:
                walk(child, identifier, title_num, citation, child_sort)
                child_sort += 1

    top_sort = 0
    for el in main:
        if _local_name(el) in STRUCTURAL_TAGS:
            walk(el, None, None, None, top_sort)
            top_sort += 1

    return IRDocument(nodes=nodes, statute_versions=versions)
