# State Ingestion Pipeline

Owns: the state format audit, and the per-state statute-text ingestion adapters.

## Status

- **Format audit — done.** All 50 states + DC classified into Tier A/B/C by
  checking each state's own official site directly, not the unverified
  vaquill.ai vendor blog. See [`audit/README.md`](audit/README.md) for the
  summary and [`audit/state_tiers.json`](audit/state_tiers.json) /
  [`audit/state_tiers.csv`](audit/state_tiers.csv) for the full data.
  **7 Tier A, 32 Tier B, 12 Tier C** — materially harder than the tech
  spec's "~10 states need Phase 1.5" assumption; re-scope accordingly.
- **LegiScan client — done.** `src/state_ingestion/sources/legiscan/client.py`,
  for bill-tracking/change detection only (see its docstring on why it is
  never a statute-text source).
- **Adapters — 4 implemented, 2 patterns demonstrated:**
  - `NY` (New York, Tier A) — Open Legislation API, supports point-in-time
    (`as_of`) retrieval.
  - `MI` (Michigan, Tier A) — bulk XML files, 1 req/sec self-throttled per
    the state's own Automated Data Collection Policy.
  - `DC` (District of Columbia, Tier A) — bulk XML via GitHub
    (`dccouncil/law-xml`), resolves the format's own `xi:include` tree.
  - `MD` (Maryland, Tier B) — HTML scraper + source-hash diffing, the
    pattern every other Tier B state follows per
    `docs/mvp-tech-spec.md` §7.
- **Common interface — done.** `common/adapter_base.py`'s `StateAdapter` /
  `StructuredSourceAdapter` / `ScrapedSourceAdapter`, `common/ir.py`'s
  intermediate representation, and `registry.py` wiring new states in. See
  `registry.py`'s docstring for the exact steps to add one.

## Format audit

The audit described in `docs/mvp-tech-spec.md` §2 ("Phase 1.5 workstream")
classifies all 50 states + DC into:
- **Tier A** — structured bulk data available (API or bulk XML/JSON/CSV).
- **Tier B** — HTML scraping viable (consistent, scrapeable URL pattern).
- **Tier C** — no viable automated path found, defer to Phase 2.

Do not trust secondary-source claims about which tier a state falls into
(the research report flagged one vendor blog's state-by-state claims as
unverified) — check each state's own legislative website directly. 12 of 51
entries in this audit are themselves marked `unverified` (bot-blocking,
JS-only rendering, or an SSL error on the state's own server) and need a
follow-up re-check before an adapter is built against them — see
`audit/README.md`'s list.

## Setup

```
cd apps/ingestion/state
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"   # Windows
.venv/bin/python -m pip install -e ".[dev]"       # macOS/Linux
.venv/Scripts/python -m pytest tests/ -v
```

LegiScan and NY need API keys: set `LEGISCAN_API_KEY` (already in the
repo's root `.env`) and `NY_SENATE_API_KEY` (free signup at
legislation.nysenate.gov; not yet in `.env` — add it there, this app's
`config.py` reads the same root `.env` file).

## What's left for a follow-up pass

- Re-verify the 12 `unverified` audit entries with a real browser (several
  were JS-rendered SPAs or blocked bare HTTP fetches).
- Build adapters for the remaining Tier A states (CA, UT, VA, IL) and start
  working through the 32 Tier B states — each follows the `MarylandAdapter`
  pattern, but note Maryland's own article-code mapping is itself
  unresolved (see `sources/md/scraper.py`'s docstring) and most other Tier B
  states will need their own URL-enumeration logic (e.g. crawling a table of
  contents page first, per the per-state notes in `audit/state_tiers.json`).
- No `normalize.py`/load step yet (parallel to the federal app's own gap) —
  adapters produce `IRDocument`s; writing them into the Postgres schema from
  `docs/mvp-tech-spec.md` §4 is unbuilt.
- LegiScan's change-detection signal (`enacted_bills_since`) isn't wired to
  trigger a state adapter re-run yet — currently a standalone client.
