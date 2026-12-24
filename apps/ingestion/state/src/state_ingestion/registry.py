"""Registry of all implemented state adapters, keyed by two-letter postal
abbreviation. This is the one place a new state's adapter gets wired in --
everything else (the adapter class itself, its client/scraper module) lives
under `sources/<state>/` following the pattern in `common.adapter_base`.

Adding a new state:
1. Check `audit/state_tiers.json` for its tier and confidence. If it's
   `unverified`, re-verify against the state's own site first (see
   `audit/README.md`).
2. Create `sources/<abbr>/` with a `client.py` (Tier A: API/bulk-file
   client) or `scraper.py` (Tier B: HTML scraper), plus an `adapter.py`
   subclassing `StructuredSourceAdapter` or `ScrapedSourceAdapter` from
   `common.adapter_base`.
3. Register the adapter class below.
4. Add tests mirroring `tests/test_ny_adapter.py` (Tier A) or
   `tests/test_md_adapter.py` (Tier B), built from real fetched samples --
   not invented fixtures -- per this project's verification standard.
"""

from __future__ import annotations

from state_ingestion.common.adapter_base import StateAdapter
from state_ingestion.sources.dc.adapter import DcAdapter
from state_ingestion.sources.md.adapter import MarylandAdapter
from state_ingestion.sources.mi.adapter import MichiganAdapter
from state_ingestion.sources.ny.adapter import NewYorkAdapter

ADAPTERS: dict[str, type[StateAdapter]] = {
    "NY": NewYorkAdapter,
    "MI": MichiganAdapter,
    "DC": DcAdapter,
    "MD": MarylandAdapter,
}


def get_adapter_class(state_abbr: str) -> type[StateAdapter]:
    try:
        return ADAPTERS[state_abbr.upper()]
    except KeyError as exc:
        raise KeyError(
            f"no adapter registered for {state_abbr!r}; implemented: {sorted(ADAPTERS)}. "
            "See audit/state_tiers.json for tier/confidence before building one."
        ) from exc
