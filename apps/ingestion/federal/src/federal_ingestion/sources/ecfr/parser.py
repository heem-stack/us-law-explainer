"""Parser for the eCFR "full text" XML format (docs/mvp-tech-spec.md §2, §7).

This is GPO's legacy DIVn markup (DIV1..DIV8), not USLM: each level of the
CFR hierarchy (title/subtitle/chapter/subchapter/part/subpart/section) is a
`<DIVn TYPE="...">` element, and `TYPE` (not the tag name) tells you which
level you're at. Each DIV carries a `hierarchy_metadata` attribute holding a
JSON blob with a ready-made official `citation` string — but it is
inconsistently HTML-entity-escaped (sometimes once, sometimes twice,
depending on how deep the DIV is nested in the source document), so it must
be unescaped defensively before `json.loads`.

Only `SECTION`-type DIVs carry actual regulatory text (in `<P>` children);
everything above that is pure structure.

Identifier stability: `hierarchy_metadata`'s `path` embeds a
`_SUBSTITUTE_DATE_` placeholder (e.g.
"/on/_SUBSTITUTE_DATE_/title-1/part-1") meant for a *date-specific view URL*,
not a stable node identity. `code_node.identifier` must NOT vary by `as_of`
— `schema_writer` looks up an existing code_node by identifier to decide
whether to reuse it or create a new one, and compares `source_hash` only
within whatever node that resolves to. If the identifier embedded the
as-of date, parsing the same part on two different days would mint two
unrelated code_node rows instead of one row with two statute_versions,
silently defeating change detection across every daily ingestion run. So
the date is stripped entirely from `identifier` (kept only in
`source_url`, where a date-specific link is actually correct).
"""

from __future__ import annotations

import html
import json
from datetime import date

from lxml import etree

from federal_ingestion.common.hashing import source_hash
from federal_ingestion.common.ir import IRCodeNode, IRDocument, IRStatuteVersion

DIV_TYPE_TO_NODE_TYPE = {
    "TITLE": "title",
    "SUBTITLE": "subtitle",
    "CHAPTER": "chapter",
    "SUBCHAPTER": "subchapter",
    "PART": "part",
    "SUBPART": "subpart",
    "SECTION": "section",
}


def _hierarchy_metadata(el: etree._Element) -> dict:
    raw = el.get("hierarchy_metadata")
    if not raw:
        return {}
    for candidate in (raw, html.unescape(raw)):
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    return {}


def _heading_text(el: etree._Element) -> str | None:
    head_el = el.find("HEAD")
    if head_el is None:
        return None
    text = "".join(head_el.itertext()).strip()
    return text or None


def _section_text(el: etree._Element) -> str:
    parts = ["".join(p.itertext()).strip() for p in el.findall("P")]
    parts = [p for p in parts if p]
    return "\n".join(parts)


def parse_ecfr_part(xml_bytes: bytes, *, title_number: int, as_of: date) -> IRDocument:
    root = etree.fromstring(xml_bytes)

    if not root.tag.startswith("DIV") or DIV_TYPE_TO_NODE_TYPE.get(root.get("TYPE") or "") is None:
        # Fails loudly instead of silently walking into `walk()`'s "unknown
        # TYPE -> return immediately" branch and producing an empty
        # IRDocument for what looked like a successful parse.
        raise ValueError(
            f"Expected a DIVn root with a recognized TYPE (got tag={root.tag!r}, "
            f"TYPE={root.get('TYPE')!r}) -- is this really an eCFR full-text XML response?"
        )

    nodes: list[IRCodeNode] = []
    versions: list[IRStatuteVersion] = []

    def walk(el: etree._Element, parent_identifier: str | None, sort_order: int) -> None:
        div_type = el.get("TYPE")
        node_type = DIV_TYPE_TO_NODE_TYPE.get(div_type or "")
        if node_type is None:
            return

        meta = _hierarchy_metadata(el)
        raw_path = meta.get("path") or f"/on/_SUBSTITUTE_DATE_/us/cfr/t{title_number}/{el.get('N', '')}"
        # Stable across `as_of` values — see module docstring. Strip the
        # "/on/_SUBSTITUTE_DATE_" prefix instead of substituting a date into it.
        stable_suffix = raw_path.split("_SUBSTITUTE_DATE_", 1)[-1]
        identifier = f"/us/cfr{stable_suffix}"
        citation = meta.get("citation") or f"{title_number} CFR {el.get('N', '')}"
        heading = _heading_text(el)

        nodes.append(
            IRCodeNode(
                identifier=identifier,
                parent_identifier=parent_identifier,
                node_type=node_type,  # type: ignore[arg-type]
                citation=citation,
                heading=heading,
                sort_order=sort_order,
                source_url=f"https://www.ecfr.gov/on/{as_of.isoformat()}{stable_suffix}"
                if meta.get("path")
                else None,
            )
        )

        if node_type == "section":
            raw_text = _section_text(el)
            if raw_text:
                versions.append(
                    IRStatuteVersion(
                        code_node_identifier=identifier,
                        effective_date=as_of,
                        status="active",
                        raw_text=raw_text,
                        raw_format="ecfr_xml",
                        source_hash=source_hash(raw_text),
                    )
                )
            return  # sections are leaves; don't recurse into their <P> text as children

        child_sort = 0
        for child in el:
            if child.tag.startswith("DIV"):
                walk(child, identifier, child_sort)
                child_sort += 1

    walk(root, None, 0)

    return IRDocument(nodes=nodes, statute_versions=versions)
