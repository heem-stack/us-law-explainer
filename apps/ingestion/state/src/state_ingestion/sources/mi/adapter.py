"""Michigan adapter: maps `client.py`'s parsed chapter dict onto the common
IR (see `common.adapter_base.StructuredSourceAdapter`).

Michigan's bulk XML has no historical point-in-time retrieval (the live
files are the current law only, with monthly archives back to 2013 as
separate snapshots per the Automated Data Collection Policy) -- `fetch()`
raises if `as_of` is given, rather than silently ignoring it.
"""

from __future__ import annotations

from datetime import date

from state_ingestion.common.adapter_base import StructuredSourceAdapter
from state_ingestion.common.hashing import source_hash
from state_ingestion.common.ir import IRCodeNode, IRDocument, IRStatuteVersion
from state_ingestion.sources.mi.client import MiLegislatureClient, parse_chapter

# A handful of chapter numbers to start with; the full set is enumerable
# only by crawling the directory listing at legislature.mi.gov/documents/mcl/
# (there is no index file), left for a follow-up pass.
MICHIGAN_CHAPTER_NUMBERS = ["1", "5"]


def _flatten(statute: dict, parent_identifier: str, chapter_number: str, path: list[int]) -> list[dict]:
    identifier = f"/mi/mcl/ch{chapter_number}/" + ".".join(str(p) for p in path)
    flat = [{**statute, "_identifier": identifier, "_parent_identifier": parent_identifier}]
    for i, child in enumerate(statute.get("children", [])):
        flat.extend(_flatten(child, identifier, chapter_number, [*path, i]))
    return flat


class MichiganAdapter(StructuredSourceAdapter):
    state_abbr = "MI"
    state_name = "Michigan"

    def __init__(self, chapter_numbers: list[str] | None = None) -> None:
        # `is None`, not `chapter_numbers or ...` -- an explicitly empty
        # list must mean "fetch nothing," not silently fall back to the
        # defaults (`[] or MICHIGAN_CHAPTER_NUMBERS` would substitute them).
        self.chapter_numbers = chapter_numbers if chapter_numbers is not None else MICHIGAN_CHAPTER_NUMBERS

    def fetch(self, as_of: date | None = None) -> IRDocument:
        if as_of is not None:
            raise NotImplementedError(
                "Michigan's bulk XML has no documented historical-date retrieval; "
                "the files are current-law only (monthly archives exist as separate "
                "snapshots, not a parameterized API)."
            )

        doc = IRDocument(jurisdiction=self.jurisdiction())
        with MiLegislatureClient() as client:
            for chapter_number in self.chapter_numbers:
                xml_bytes = client.get_chapter_xml(chapter_number)
                chapter = parse_chapter(xml_bytes)
                chapter_identifier = f"/mi/mcl/ch{chapter_number}"

                nodes = [
                    IRCodeNode(
                        identifier=chapter_identifier,
                        parent_identifier=None,
                        node_type="chapter",
                        citation=f"MCL ch. {chapter['name']}",
                        heading=chapter["title"],
                        sort_order=0,
                        source_url=f"https://www.legislature.mi.gov/documents/mcl/Chapter%20{chapter_number}.xml",
                    )
                ]
                statute_versions: list[IRStatuteVersion] = []

                flat_statutes = []
                for i, s in enumerate(chapter["statutes"]):
                    flat_statutes.extend(_flatten(s, chapter_identifier, chapter_number, [i]))

                for i, s in enumerate(flat_statutes):
                    nodes.append(
                        IRCodeNode(
                            identifier=s["_identifier"],
                            parent_identifier=s["_parent_identifier"],
                            node_type="section",
                            citation=f"MCL {s['name']}" if s["name"] else f"MCL ch. {chapter['name']}",
                            heading=s.get("heading"),
                            sort_order=i,
                            source_url=None,
                        )
                    )
                    if s.get("text"):
                        statute_versions.append(
                            IRStatuteVersion(
                                code_node_identifier=s["_identifier"],
                                effective_date=date.today(),
                                status="repealed" if s.get("repealed") else "active",
                                raw_text=s["text"],
                                raw_format="state_xml",
                                source_hash=source_hash(s["text"]),
                            )
                        )

                doc = doc.merge(IRDocument(jurisdiction=doc.jurisdiction, nodes=nodes, statute_versions=statute_versions))

        return doc
