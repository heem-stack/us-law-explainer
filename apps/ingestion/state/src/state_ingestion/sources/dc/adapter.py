"""DC adapter: maps `client.py`'s resolved container tree onto the common IR.

No historical point-in-time retrieval is documented for this bulk XML
export (it mirrors the live code); `fetch()` raises if `as_of` is given.
"""

from __future__ import annotations

from datetime import date

from state_ingestion.common.adapter_base import StructuredSourceAdapter
from state_ingestion.common.hashing import source_hash
from state_ingestion.common.ir import IRCodeNode, IRDocument, IRStatuteVersion
from state_ingestion.sources.dc.client import DcCodeClient, walk_title

# container prefix (as it literally appears in index.xml, e.g. "Chapter") ->
# our IR NodeType vocabulary. Falls back to "section" for an unrecognized
# prefix rather than raising, since DC's title structure varies (not every
# title has every level).
_PREFIX_MAP = {
    "Title": "title",
    "Chapter": "chapter",
    "Subchapter": "subchapter",
    "Part": "part",
    "Subpart": "subpart",
    "Unit": "chapter",
    "Division": "chapter",
}

# A handful of titles to start with; DC Code runs Title 1-51 plus 29A and 99.
DC_TITLE_NUMBERS = ["1"]


def _flatten_container(
    container: dict, parent_identifier: str | None, path: str, citation_prefix: str
) -> list[dict]:
    """`citation_prefix` carries the full ancestry down the recursion (e.g.
    "D.C. Code tit. 1, ch. 1, subch. II"), so a container's own citation is
    always its full breadcrumb, not just its own prefix+num. Two different
    containers can share a bare "Part A" label under different parents
    (confirmed against the real Title 1 data: two separate "Part A"
    containers exist under different subchapters) -- without the full
    ancestry, their citations would collide and corrupt the
    (jurisdiction_id, citation) dedup key used when loading."""
    identifier = f"{path}/{container.get('num') or ''}" if container.get("num") else path
    node_type = _PREFIX_MAP.get(container.get("prefix") or "", "section")
    own_label = (
        f"{container['prefix']} {container['num']}" if container.get("num") else None
    )
    citation = f"{citation_prefix}, {own_label}" if own_label else citation_prefix
    flat = [
        {
            "_kind": "container",
            "_identifier": identifier,
            "_parent_identifier": parent_identifier,
            "node_type": node_type,
            "_citation": citation,
            "heading": container.get("heading"),
        }
    ]
    for child in container.get("containers", []):
        flat.extend(_flatten_container(child, identifier, identifier, citation))
    for section in container.get("sections", []):
        # Previously hardcoded a literal "title" segment here instead of
        # using the actual title-rooted `identifier` this container built up
        # (`path`/`identifier` already carries "/dc/code/title{N}/..."), so
        # every section across every title collapsed onto the same
        # "/dc/code/title/{num}" prefix regardless of which title it came
        # from. Harmless today only because DC's own section numbers (e.g.
        # "1-101") already encode the title number, but the identifier
        # didn't actually reflect the container hierarchy it was built from.
        section_identifier = f"{identifier}/section/{section['num']}"
        flat.append(
            {
                "_kind": "section",
                "_identifier": section_identifier,
                "_parent_identifier": identifier,
                "num": section["num"],
                "heading": section.get("heading"),
                "text": section.get("text", ""),
            }
        )
    return flat


class DcAdapter(StructuredSourceAdapter):
    state_abbr = "DC"
    state_name = "District of Columbia"

    def __init__(self, title_numbers: list[str] | None = None, max_sections_per_title: int | None = 50) -> None:
        # `is None`, not `title_numbers or ...` -- an explicitly empty list
        # must mean "fetch nothing," not silently substitute the defaults.
        self.title_numbers = title_numbers if title_numbers is not None else DC_TITLE_NUMBERS
        self.max_sections_per_title = max_sections_per_title

    def fetch(self, as_of: date | None = None) -> IRDocument:
        if as_of is not None:
            raise NotImplementedError(
                "dccouncil/law-xml mirrors the live D.C. Code with no documented "
                "historical-date retrieval; use the law-xml-codified repo's own "
                "release history for point-in-time needs instead."
            )

        doc = IRDocument(jurisdiction=self.jurisdiction())
        with DcCodeClient() as client:
            for title_number in self.title_numbers:
                tree = walk_title(client, title_number, max_sections=self.max_sections_per_title)
                root_identifier = f"/dc/code/title{title_number}"
                flat = _flatten_container(tree, None, root_identifier, "D.C. Code")

                nodes: list[IRCodeNode] = []
                statute_versions: list[IRStatuteVersion] = []
                for i, entry in enumerate(flat):
                    if entry["_kind"] == "container":
                        nodes.append(
                            IRCodeNode(
                                identifier=entry["_identifier"],
                                parent_identifier=entry["_parent_identifier"],
                                node_type=entry["node_type"],
                                citation=entry["_citation"],
                                heading=entry.get("heading"),
                                sort_order=i,
                                source_url=None,
                            )
                        )
                    else:
                        nodes.append(
                            IRCodeNode(
                                identifier=entry["_identifier"],
                                parent_identifier=entry["_parent_identifier"],
                                node_type="section",
                                citation=f"D.C. Code § {entry['num']}",
                                heading=entry.get("heading"),
                                sort_order=i,
                                source_url=(
                                    f"https://code.dccouncil.gov/us/dc/council/code/sections/{entry['num']}"
                                ),
                            )
                        )
                        if entry.get("text"):
                            statute_versions.append(
                                IRStatuteVersion(
                                    code_node_identifier=entry["_identifier"],
                                    effective_date=date.today(),
                                    status="active",
                                    raw_text=entry["text"],
                                    raw_format="state_xml",
                                    source_hash=source_hash(entry["text"]),
                                )
                            )

                doc = doc.merge(IRDocument(jurisdiction=doc.jurisdiction, nodes=nodes, statute_versions=statute_versions))

        return doc
