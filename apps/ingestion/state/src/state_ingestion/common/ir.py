"""Common intermediate representation (IR) for state sources.

Mirrors `apps/ingestion/federal/src/federal_ingestion/common/ir.py`'s shape so a
later shared `normalize.py` step can treat federal and state IR documents the
same way, without this app importing from or editing the federal app (each
ingestion app owns its own copy per the project's directory-ownership split).

Every per-state adapter (declarative parser for Tier A states; scraper +
source-hash diffing for Tier B states, per docs/mvp-tech-spec.md §7) produces
these shapes regardless of the state's own API/HTML dialect. `IRCodeNode.identifier`
is a source-stable path (e.g. "/ny/consolidated-laws/pen/s1.0" or
"/tx/penal-code/t1/ch1/s1.01") used only to link a node to its parent and to its
statute version within one ingestion run; it is not persisted verbatim as a
database id.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel

NodeType = Literal[
    "title", "subtitle", "chapter", "subchapter", "part", "subpart", "article", "section", "subsection"
]

# 'state_xml' - a state's own structured XML/JSON/CSV dialect (Tier A adapters)
# 'html_scrape' - parsed out of a state's browsable per-section HTML (Tier B adapters)
RawFormat = Literal["state_xml", "html_scrape"]

StatuteStatus = Literal["active", "amended", "repealed", "superseded"]


class IRCodeNode(BaseModel):
    identifier: str
    parent_identifier: str | None
    node_type: NodeType
    citation: str
    heading: str | None = None
    sort_order: int | None = None
    source_url: str | None = None


class IRStatuteVersion(BaseModel):
    code_node_identifier: str
    effective_date: date
    end_date: date | None = None
    status: StatuteStatus = "active"
    raw_text: str
    raw_format: RawFormat
    source_hash: str


class IRJurisdiction(BaseModel):
    level: Literal["state"] = "state"
    name: str
    abbreviation: str


class IRDocument(BaseModel):
    """One parsed source document: a jurisdiction plus its code nodes and
    statute versions, ready for a `normalize.py` step to merge with other
    sources and write out to the target schema (docs/mvp-tech-spec.md §4)."""

    jurisdiction: IRJurisdiction
    nodes: list[IRCodeNode] = []
    statute_versions: list[IRStatuteVersion] = []

    def merge(self, other: "IRDocument") -> "IRDocument":
        if other.jurisdiction.abbreviation != self.jurisdiction.abbreviation:
            raise ValueError(
                f"cannot merge documents for different jurisdictions: "
                f"{self.jurisdiction.abbreviation} vs {other.jurisdiction.abbreviation}"
            )
        return IRDocument(
            jurisdiction=self.jurisdiction,
            nodes=[*self.nodes, *other.nodes],
            statute_versions=[*self.statute_versions, *other.statute_versions],
        )
