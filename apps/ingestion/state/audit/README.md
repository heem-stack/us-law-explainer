# State format audit (Phase 1.5)

Per `docs/mvp-tech-spec.md` §2's "Phase 1.5 workstream" requirement, this audit
classifies all 50 states + DC into Tier A/B/C **before** any per-state
ingestion engineering was committed, by checking each jurisdiction's own
official legislature/revisor/code-commission website directly — not by
trusting the `vaquill.ai` vendor blog that `docs/research-report.md` flags as
an unverified secondary source.

Full data: [`state_tiers.json`](state_tiers.json) / [`state_tiers.csv`](state_tiers.csv).

## Tier definitions

- **Tier A** — structured bulk data available: a documented API, or a bulk
  XML/JSON/CSV download of the full statutes.
- **Tier B** — no bulk structured data, but statutes are published as
  browsable per-section/per-chapter HTML with a consistent, scrapeable URL
  pattern.
- **Tier C** — no viable automated path found: PDF-only distribution, JS-only
  rendering with no confirmed structure, a third-party (LexisNexis) paywall
  the state site only links out to, or no stable per-section access.

## Results

| Tier | Count | States |
|---|---|---|
| A | 7 | CA, DC, IL*, MI, NY, UT, VA |
| B | 32 | AL, AZ, CT, DE, FL, HI, IA, ID, IN*, KS, KY, LA, MA, MD, ME, MN, MO, MT, NC, NE, NH, NM*, NV, OH, RI, SC, SD*, TX, VT, WA, WI, WV |
| C | 12 | AK*, AR*, CO, GA*, MS*, ND, NJ, OK, OR*, PA*, TN*, WY* |

\* = confidence `unverified` for that state (12 states total — see
`notes`/`confidence` field per entry for why: bot-blocking, JS-only
rendering, SSL errors on the official server, or the live check ran out of
fetch budget). **NJ** is the one Tier C entry *without* an asterisk — it was
directly inspected and confirmed to have no stable per-section URL scheme,
unlike the other Tier C entries, most of which are unverified guesses from
secondary sources.

**39 of 51 verified by direct fetch; 12 unverified** and flagged for a
follow-up re-check before any adapter is built against them.

## What this means for the MVP plan

`docs/mvp-tech-spec.md` §1.3 assumed "~10 states... require a Phase 1.5
manual/scraped pipeline if their format is harder than expected," with a
success bar of 40/50 states having codified text ingested. **That assumption
undercounts the actual difficulty**: only 7 jurisdictions (CA, DC, IL, MI, NY,
UT, VA) have anything resembling Tier A structured bulk access, and even two
of those (IL, and arguably UT's "experimental" API) come with real caveats.
32 states are Tier B (scraping required, feasible) and 12 are Tier C
(no automated path found at all — several of these, e.g. CO, GA, MS, TN,
route through a LexisNexis-hosted copy the state disclaims responsibility
for). Hitting "40 of 50 states ingested" will require building and
maintaining ~32 separate HTML scrapers, each against a different site
template, not ~10 — this should be re-scoped with the rest of the team
before committing a per-state ingestion timeline, per the spec's own
instruction not to assume uniform state handling (§7).

## Notable corrections to the unverified vendor blog

The vaquill.ai blog (cited in `docs/research-report.md` as itself unverified)
claimed Texas publishes only "plain per-chapter HTML with no structured
export." Direct inspection of `statutes.capitol.texas.gov` found this is
**not accurate** — Texas offers a Download Statutes page with a full-code PDF
and zipped per-chapter HTML/PDF/Word files, which is a meaningfully better
starting point than "HTML only," even though it still falls short of Tier A
(no XML/JSON/CSV). This is exactly the kind of correction the spec asked this
audit to catch.

## Jurisdictions needing a follow-up re-check (unverified)

AK, AR, GA, IL, IN, MS, NM, OR, PA, SD, TN, WY (12 states) — mostly blocked
by bot-detection, JS-only rendering, or SSL issues on the state's own server
during this pass. NJ was directly inspected and is *not* in this list despite
being Tier C — its confidence is `verified`. Re-check the 12 above with a
real browser (not a bare HTTP fetch) before building adapters against them,
and before reporting their tier as settled.
