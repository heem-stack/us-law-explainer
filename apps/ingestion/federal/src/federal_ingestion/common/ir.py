"""Common intermediate representation (IR).

Every source client/parser (USLM, eCFR, GovInfo, Congress.gov) produces these
shapes, regardless of the source's own XML/JSON dialect. `normalize.py` then
maps the IR onto the target schema (jurisdiction / code_node / statute_version,
per docs/mvp-tech-spec.md §4) without each parser needing to know about SQL,
SQLAlchemy, or Postgres.

`IRCodeNode.identifier` is a source-stable path (e.g. "/us/usc/t1/ch1/s1" or
"/us/cfr/t1/p1/s1.1") used only to link a node to its parent and to its
statute version within one ingestion run; it is not persisted verbatim as a
database id.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel

# code_node.node_type is an unconstrained TEXT column (schema §4) — these are
# the values this pipeline's parsers actually produce, not an exhaustive enum.
NodeType = str

RawFormat = Literal["uslm_xml", "ecfr_xml", "govinfo_xml", "congress_json"]

StatuteStatus = Literal["active", "amended", "repealed", "superseded"]


class IRCodeNode(BaseModel):
    identifier: str
    parent_identifier: str | None
    node_type: NodeType
    citation: str
    heading: str | None = None
    sort_order: int | None = None
    source_url: str | None = None
    # A citation this node amends/affects, if the source states one at parse
    # time (e.g. a Federal Register document's own `<CFR>` element naming
    # the CFR part it amends). Not yet written anywhere by `schema_writer` —
    # the documented schema's `citation_edge` table is the real destination
    # for this relationship; carrying it through the IR means that wiring,
    # when it happens, doesn't need to re-parse the source XML to find it.
    amends_citation: str | None = None


class IRStatuteVersion(BaseModel):
    code_node_identifier: str
    effective_date: date
    end_date: date | None = None
    status: StatuteStatus = "active"
    raw_text: str
    raw_format: RawFormat
    source_hash: str


class IRJurisdiction(BaseModel):
    level: Literal["federal", "state"] = "federal"
    name: str = "United States"
    abbreviation: str = "US"


class IRDocument(BaseModel):
    """One parsed source document: a jurisdiction plus its code nodes and
    statute versions, ready for `normalize.py` to merge with other sources
    and write out to the target schema."""

    jurisdiction: IRJurisdiction = IRJurisdiction()
    nodes: list[IRCodeNode] = []
    statute_versions: list[IRStatuteVersion] = []

    def merge(self, other: "IRDocument") -> "IRDocument":
        return IRDocument(
            jurisdiction=self.jurisdiction,
            nodes=[*self.nodes, *other.nodes],
            statute_versions=[*self.statute_versions, *other.statute_versions],
        )
