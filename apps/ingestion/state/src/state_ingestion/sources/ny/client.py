"""New York Senate Open Legislation API client.

Confirmed Tier A source: documented REST API at base /api/3/laws, free API
key, rate limit 10 req/sec / 4 concurrent connections per key (effective
Dec 1, 2026, per https://legislation.nysenate.gov/docs).

Endpoint shapes below were read directly from the open-source
OpenLegislation project's controller/view classes (dev branch), since the
public docs site's Laws sub-page 404'd at the time of this audit:
  https://github.com/nysenate/OpenLegislation
  src/main/java/gov/nysenate/openleg/api/legislation/law/LawGetCtrl.java
  src/main/java/gov/nysenate/openleg/api/legislation/law/view/*.java

Confirmed endpoints used here:
  GET /api/3/laws                        -> list of laws (LawInfoView)
  GET /api/3/laws/{lawId}                -> law tree (LawTreeView), optional
                                             `date` (ISO date, defaults to
                                             latest), `full` (bool, include
                                             text), `fromLocation`, `depth`
  GET /api/3/laws/{lawId}/{locationId}   -> one document (LawDocWithRefsView),
                                             optional `date` (ISO date,
                                             defaults to latest) for
                                             retrieving the law as it read on
                                             a specific past date, per
                                             mvp-tech-spec.md §2's NY row.

Response field names are Jackson-serialized Java getters (lawId, lawName,
locationId, title, docType, docLevelId, activeDate, repealed, text,
documents, ...) per the view classes above; this client does not assume an
envelope shape beyond the documented `result` key used by OpenLegislation's
BaseResponse, and defends against its absence.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import httpx

from state_ingestion.common.hashing import source_hash
from state_ingestion.common.ir import IRCodeNode, IRDocument, IRJurisdiction, IRStatuteVersion
from state_ingestion.config import settings

BASE_URL = "https://legislation.nysenate.gov/api/3"

# OpenLegislation docType -> our node_type vocabulary (common/ir.py NodeType).
# NY's law tree uses its own docType strings (CHAPTER, ARTICLE, TITLE, SECTION,
# PART, SUBPART, ...); unrecognized types fall back to "section" rather than
# raising, since the tree can be deeper than our IR's enum in some codes.
_DOC_TYPE_MAP = {
    "CHAPTER": "title",
    "ARTICLE": "chapter",
    "TITLE": "subchapter",
    "PART": "part",
    "SUBPART": "subpart",
    "SECTION": "section",
}


class NySenateApiError(RuntimeError):
    pass


class NySenateClient:
    def __init__(self, api_key: str | None = None, *, timeout: float = 30.0) -> None:
        self.api_key = api_key or settings.ny_senate_api_key
        if not self.api_key:
            raise NySenateApiError(
                "No NY Senate API key configured. Set NY_SENATE_API_KEY in the repo's .env "
                "(obtain one at https://legislation.nysenate.gov)."
            )
        self._client = httpx.Client(base_url=BASE_URL, timeout=timeout)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "NySenateClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _get(self, path: str, **params: Any) -> dict[str, Any]:
        query = {"key": self.api_key, **{k: v for k, v in params.items() if v is not None}}
        resp = self._client.get(path, params=query)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("success") is False:
            raise NySenateApiError(f"GET {path} failed: {payload.get('message', payload)}")
        return payload

    def list_laws(self) -> list[dict[str, Any]]:
        """GET /api/3/laws -- all law chapters/types NY publishes (e.g. PEN =
        Penal Law, EDN = Education Law). Each has a `lawId` used below.

        The envelope shape wasn't confirmed against a live call (this
        endpoint has no test coverage yet); defends against `result` being
        either a bare list or a dict with an `items` key, rather than
        assuming one and crashing with AttributeError on the other."""
        payload = self._get("/laws", limit=1000)
        result = payload.get("result", [])
        if isinstance(result, list):
            return result
        return result.get("items", [])

    def get_law_tree(
        self, law_id: str, *, as_of: date | None = None, full_text: bool = False
    ) -> dict[str, Any]:
        """GET /api/3/laws/{lawId} -- the law's full chapter/article/section
        tree. `as_of` maps to the API's `date` param: the tree as published on
        that date (defaults to latest). `full_text=True` embeds each node's
        text inline (fewer requests, larger payload) instead of fetching each
        document separately via get_document()."""
        payload = self._get(f"/laws/{law_id}", date=as_of.isoformat() if as_of else None, full=full_text)
        return payload.get("result", {})

    def get_document(self, law_id: str, location_id: str, *, as_of: date | None = None) -> dict[str, Any]:
        """GET /api/3/laws/{lawId}/{locationId} -- one section/article's text.
        `as_of` maps to the API's `date` param: the document as it read on
        that date (defaults to latest) -- this is the point-in-time retrieval
        docs/mvp-tech-spec.md §2 calls out for NY specifically."""
        payload = self._get(
            f"/laws/{law_id}/{location_id}", date=as_of.isoformat() if as_of else None
        )
        return payload.get("result", {})


def _child_documents(node: dict[str, Any]) -> list[dict[str, Any]]:
    """A node's `documents` field holds its children, but -- confirmed
    against the real live API, not just the OpenLegislation source code
    (which didn't show this wrapping) -- it's serialized as
    `{"items": [...]}`, not a bare list. The hand-built test fixture used
    while this client had no live verification got this wrong too; both are
    fixed together. Defends against a bare list as well in case the shape
    varies by endpoint/version."""
    documents = node.get("documents")
    if documents is None:
        return []
    if isinstance(documents, list):
        return documents
    if isinstance(documents, dict):
        return documents.get("items", [])
    raise NySenateApiError(
        f"unexpected 'documents' shape on node {node.get('locationId')!r}: {type(documents).__name__}"
    )


def _normalize_text(text: str) -> str:
    """The real API's `text` field contains **literal** two-character `\\n`
    escape sequences (backslash + letter n) in place of real line breaks --
    confirmed against a live fetch (NY Penal Law § 40.00): `repr(text)`
    shows `'...an affirmative defense\\\\nthat the defendant...'`, and a
    direct substring search for the real control-character newline (chr(10))
    in that same text returns nothing, while a search for the literal
    two-char sequence chr(92)+"n" does. This is NY's own source data, not
    something introduced by this client or a JSON-escaping bug here --
    json.loads() already turned any *correctly* escaped `"\\n"` in the raw
    HTTP response into a real newline before this code ever sees it, so a
    literal `\\n` surviving past that step can only mean NY's own backend
    wrote those two characters into the field's actual content. Found live
    on usalawexplained.com after the first real NY ingestion (see
    INGESTION_LOG.md) via a web-frontend data-quality report; no legitimate
    statute text would contain a literal backslash-n, so converting it to a
    real line break is the correct reading, not a guess."""
    return text.replace("\\n", "\n")


def _flatten_tree(node: dict[str, Any], parent_identifier: str | None, law_id: str) -> list[dict[str, Any]]:
    """Walk a LawTreeView `documents` tree (root LawNodeView, recursive
    `documents` children) into a flat list of node dicts, each carrying its
    own `_parent_identifier` for IR construction."""
    location_id = node.get("locationId") or node.get("docLevelId") or ""
    identifier = f"/{law_id}/{location_id}"
    flat = [{**node, "_identifier": identifier, "_parent_identifier": parent_identifier}]
    for child in _child_documents(node):
        flat.extend(_flatten_tree(child, identifier, law_id))
    return flat


def fetch_law(
    client: NySenateClient,
    law_id: str,
    *,
    as_of: date | None = None,
) -> IRDocument:
    """Fetch one NY law chapter (e.g. "PEN" for Penal Law) as an IRDocument,
    with full text embedded per node, normalized into the code_node /
    statute_version shape from docs/mvp-tech-spec.md §4."""
    tree = client.get_law_tree(law_id, as_of=as_of, full_text=True)
    root = tree.get("documents")
    if root is None:
        raise NySenateApiError(f"law {law_id!r}: tree response had no 'documents' root: {tree!r}")

    flat_nodes = _flatten_tree(root, parent_identifier=None, law_id=law_id)

    nodes: list[IRCodeNode] = []
    statute_versions: list[IRStatuteVersion] = []
    fallback_date = as_of or date.today()

    for i, n in enumerate(flat_nodes):
        doc_type = (n.get("docType") or "SECTION").upper()
        node_type = _DOC_TYPE_MAP.get(doc_type, "section")
        # `lawName` is already e.g. "Penal Law" / "Vehicle and Traffic Law"
        # for every NY law chapter -- do not append another " Law" suffix
        # (that produced citations like "NY Penal Law Law \u00a7 1.00").
        law_name = n.get("lawName", law_id)
        citation = f"NY {law_name} \u00a7 {n.get('locationId', '')}".strip()
        nodes.append(
            IRCodeNode(
                identifier=n["_identifier"],
                parent_identifier=n["_parent_identifier"],
                node_type=node_type,
                citation=citation,
                heading=n.get("title"),
                sort_order=i,
                source_url=f"https://legislation.nysenate.gov/laws/{law_id}/{n.get('locationId', '')}",
            )
        )

        text = n.get("text")
        if text:
            status = "repealed" if n.get("repealed") else "active"
            raw_text = _normalize_text(text)
            # Each node carries its own `activeDate` -- use it as the
            # version's effective_date rather than `as_of`/today for every
            # node, since different sections of the same law chapter can
            # have been amended on different dates.
            active_date_str = n.get("activeDate")
            if active_date_str:
                try:
                    node_effective_date = date.fromisoformat(active_date_str)
                except ValueError:
                    node_effective_date = fallback_date
            else:
                node_effective_date = fallback_date
            nodes_version = IRStatuteVersion(
                code_node_identifier=n["_identifier"],
                effective_date=node_effective_date,
                status=status,
                raw_text=raw_text,
                raw_format="state_xml",
                source_hash=source_hash(raw_text),
            )
            statute_versions.append(nodes_version)

    return IRDocument(
        jurisdiction=IRJurisdiction(name="New York", abbreviation="NY"),
        nodes=nodes,
        statute_versions=statute_versions,
    )
