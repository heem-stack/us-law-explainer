"""Common interface every per-state adapter implements.

Adding a new state is meant to be: subclass `StructuredSourceAdapter` or
`ScrapedSourceAdapter`, implement `fetch()` (the only abstract method this
interface actually declares), and register it in `state_ingestion.registry`.
No adapter talks to Postgres directly — each
produces an `IRDocument` (see `common.ir`) that a separate, not-yet-built
normalize/load step consumes, matching the federal app's separation of
parsing from persistence.

Two concrete adapter shapes are expected (per docs/mvp-tech-spec.md §7):

- `StructuredSourceAdapter` for Tier A states: the state exposes a documented
  API or a bulk XML/JSON/CSV dump. Subclasses write a declarative parser for
  that dialect.
- `ScrapedSourceAdapter` for Tier B states: no structured export exists, so
  the adapter scrapes browsable per-section HTML and relies on
  `common.hashing.source_hash` to detect when a section's text has changed
  between scrapes (the spec's required source-hash diffing fallback for
  when a scraper breaks is a separate concern, left to the orchestrator).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from state_ingestion.common.ir import IRDocument, IRJurisdiction


class StateAdapter(ABC):
    """Base class for a single state's statute-text ingestion adapter."""

    #: Two-letter postal abbreviation, e.g. "NY".
    state_abbr: str
    #: Full state name, e.g. "New York".
    state_name: str
    #: Tier this adapter was built for, per the format audit ("A" or "B").
    #: Informational only — does not change adapter behavior.
    tier: str

    def jurisdiction(self) -> IRJurisdiction:
        return IRJurisdiction(name=self.state_name, abbreviation=self.state_abbr)

    @abstractmethod
    def fetch(self, as_of: date | None = None) -> IRDocument:
        """Fetch this state's code structure and statute text.

        `as_of`: for sources that support point-in-time retrieval (e.g. NY's
        Open Legislation API), return the law as it read on that date.
        `None` means "current". A source that does not support historical
        retrieval should raise `NotImplementedError` when `as_of` is given
        rather than silently ignoring it.
        """
        raise NotImplementedError


class StructuredSourceAdapter(StateAdapter):
    """Tier A: a documented API or bulk XML/JSON/CSV dump drives a declarative parser."""

    tier = "A"


class ScrapedSourceAdapter(StateAdapter):
    """Tier B: HTML-only source; scraper + source-hash diffing, per spec §7."""

    tier = "B"
