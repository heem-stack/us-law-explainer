"""NY adapter: wraps `client.py`'s raw API calls in the common `StateAdapter`
interface (see `common.adapter_base`), the shape every other state's adapter
also implements.

NY publishes its laws as a set of separate "law chapters" (Penal, Education,
Vehicle and Traffic, etc.), each with its own `lawId`. `NEW_YORK_LAW_IDS`
lists the ones ingested by default; pass `law_ids` to `NewYorkAdapter` to
override for a partial/test run.
"""

from __future__ import annotations

from datetime import date

from state_ingestion.common.adapter_base import StructuredSourceAdapter
from state_ingestion.common.ir import IRDocument
from state_ingestion.sources.ny.client import NySenateClient, fetch_law

# A handful of consolidated and unconsolidated NY law chapters to start with.
# Full list is enumerable via NySenateClient.list_laws(); this is deliberately
# a small default set rather than "all of them" for a first ingestion pass.
NEW_YORK_LAW_IDS = ["PEN", "EDN", "VAT", "DOM", "LAB"]


class NewYorkAdapter(StructuredSourceAdapter):
    state_abbr = "NY"
    state_name = "New York"

    def __init__(self, law_ids: list[str] | None = None, api_key: str | None = None) -> None:
        # `is None` (not `law_ids or ...`), so an explicitly empty list
        # means "fetch nothing" instead of silently falling back to the
        # defaults -- `[] or NEW_YORK_LAW_IDS` would otherwise substitute
        # the defaults for an intentionally empty selection.
        self.law_ids = law_ids if law_ids is not None else NEW_YORK_LAW_IDS
        self._api_key = api_key

    def fetch(self, as_of: date | None = None) -> IRDocument:
        doc = IRDocument(jurisdiction=self.jurisdiction())
        with NySenateClient(api_key=self._api_key) as client:
            for law_id in self.law_ids:
                law_doc = fetch_law(client, law_id, as_of=as_of)
                doc = doc.merge(law_doc)
        return doc
