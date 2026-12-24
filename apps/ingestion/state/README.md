# State Ingestion Pipeline

Owns: the state format audit, and the per-state statute-text ingestion adapters.

**First task:** the state format audit described in `docs/mvp-tech-spec.md` §2
("Phase 1.5 workstream") — classify all 50 states + DC into:
- **Tier A** — structured bulk data available (confirmed: New York, via the
  Open Legislation API, legislation.nysenate.gov/docs)
- **Tier B** — HTML scraping viable
- **Tier C** — no viable automated path, defer to Phase 2

Do not trust secondary-source claims about which tier a state falls into
(the research report flagged one vendor blog's state-by-state claims as
unverified) — check each state's own legislative website directly.

A LegiScan API key is available in `.env` (`LEGISCAN_API_KEY`). LegiScan
covers bill-tracking/legislative-process data across all 50 states + DC +
Puerto Rico — useful for legislative context and change detection, but it is
**not** a substitute for codified statute text, per the research report.
Use it to help detect when a state's code has changed, not as the primary
source of statute text itself.
