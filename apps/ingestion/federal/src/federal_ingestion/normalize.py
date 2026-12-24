"""Merges per-source IRDocuments (USLM, eCFR, GovInfo) into one normalized
document for a single jurisdiction, before handing off to
`common.schema_writer` (docs/mvp-tech-spec.md §7: "Normalize all sources
into one common intermediate representation before writing to the target
schema").

Each source parser already emits `IRDocument` in the shared shape (see
`common/ir.py`), so normalization here is mostly: confirm every document
agrees on the jurisdiction (federal law only has one — the United States —
so parsers never need to guess it themselves) and concatenate node/version
lists. `source_hash` is computed at parse time (`common/hashing.py`) from
each unit's own raw text, so merging documents from different sources never
collides: hashes are scoped per `code_node_identifier`, and identifiers are
already namespaced per source (e.g. `/us/usc/...` vs `/us/cfr/...` vs
`/us/fedreg/...`).
"""

from __future__ import annotations

from federal_ingestion.common.ir import IRDocument, IRJurisdiction

FEDERAL = IRJurisdiction(level="federal", name="United States", abbreviation="US")


def normalize(*documents: IRDocument) -> IRDocument:
    merged = IRDocument(jurisdiction=FEDERAL)
    for document in documents:
        if document.jurisdiction.level != "federal":
            raise ValueError(
                f"federal_ingestion only normalizes federal-level documents, got {document.jurisdiction.level!r}"
            )
        merged = merged.merge(document)
    return merged
