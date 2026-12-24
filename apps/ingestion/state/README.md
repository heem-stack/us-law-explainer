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

## Access-policy / ToS risk notes (non-lawyer engineering judgment — not legal advice)

Per `docs/research-report.md` and this repo's `contract-law-library` skill
(Landy, *The IT Digital Legal Companion*, Ch. "Terms of Use for Websites"),
state government legislative sites are a lower-risk category than the
commercial vendor sites (Municode etc.) the research flagged for ToS
exposure — but "lower risk" isn't "no risk," and automated access to a
site with no posted policy at all isn't the same as one with an explicit
yes. Status per adapter built so far:

- **MI** — lowest-risk posture: the site posts an explicit Automated Data
  Collection Policy permitting bulk collection at ≤1 req/sec, and the
  client self-throttles to exactly that limit.
- **DC** — lowest-risk posture: the site's own text says "please do not
  scrape. Instead, bulk download the HTML or XML," linking to the
  `dccouncil/law-xml` GitHub repo; the adapter fetches from that repo, not
  from `code.dccouncil.gov` itself. Following a site's own stated
  preference is both the most defensible practice and simpler engineering.
- **MD** — the unresolved case: no `robots.txt` exists (confirmed 404) and
  no terms-of-use/disclaimer link was found on `mgaleg.maryland.gov`'s
  homepage during this pass, so there is neither a posted automated-access
  policy to follow nor one to violate. The relevant doctrine here is
  browsewrap enforceability — a site's terms (if any existed) bind a visitor
  only if conspicuously presented with a real opportunity to review before
  use (Landy, Ch.16–17) — which cuts in favor of low enforceability risk
  for an unannounced policy, but note this book (2008) predates the
  specific scraping/CFAA case law (e.g. *hiQ v. LinkedIn*) that would be
  the more directly on-point authority for an automated-access dispute,
  which is outside this library's coverage.

**Before scaling the Maryland-style scraper to the other 31 Tier B
states:** check each state's own `robots.txt` and any terms-of-use page as
part of building that state's adapter (not just at audit time), give each
one a descriptive `User-Agent` identifying the scraper and a contact point
(already done in `sources/md/scraper.py`'s `_USER_AGENT`, after this
review caught the original generic `Mozilla/5.0` string spoofing a real
browser — use the same pattern for new adapters rather than a browser UA),
and self-rate-limit even where no policy is posted (mirroring MI's 1
req/sec as a reasonable default). None of this is a
substitute for an actual attorney review before public launch, which
`docs/mvp-tech-spec.md` §11 already flags as the single highest-priority
non-engineering task for the whole project.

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
- No orchestrator wiring at all (§7 calls for Airflow or Dagster): every
  adapter here is a standalone class a caller invokes manually, with no
  scheduling or data-freshness tracking. Reasonably blocked on the
  `normalize.py`/load step above existing first.
- No "human-curation fallback queue when a scraper breaks" (§7's explicit
  requirement for Tier B states) — likely integrates with `apps/review`,
  a sibling workstream; cross-team coordination needed before building it.

See `QA_REPORT.md` for a full gap-analysis + remediation pass (bugs found
and fixed, dead code removed, inter-rater cross-check with `codex exec`).
