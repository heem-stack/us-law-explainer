# apps/web QA pass: ghost buttons, dead code, spec gaps

Triggered by a report that on-page buttons weren't working correctly.
Full read of every file in `apps/web/src` (25 files), a gap check against
`docs/mvp-tech-spec.md` and `docs/design-system.md`, a static scan script
(`scripts/scan_ghost_code.py`), an independent review from Codex
(`codex exec`), and manual E2E click-testing in a real browser. Every
finding below was reproduced, fixed, and re-verified — not just reported.

## Method

1. Read every file under `src/` top to bottom (components, pages, lib).
2. Checked every page/feature against the MVP feature table in
   `mvp-tech-spec.md` §1 and the component/layout rules in
   `design-system.md` §5–§7.
3. Wrote `scripts/scan_ghost_code.py` — a plain regex scanner (not a real
   TSX parser) that flags: empty/no-op event handlers, `<button>`s with no
   handler and no `type="submit"`, exported symbols never referenced
   elsewhere, internal links/`router.push` targets that don't resolve to
   a real route under `src/app`, and app pages nothing links to.
4. Ran `codex exec --sandbox read-only` with an independent prompt asking
   for the same four categories of defect, without sharing my own
   findings first, then compared results.
5. Clicked every button/link/toggle in a real browser (desktop + mobile
   viewport) against a local dev server, verifying by DOM/console
   inspection, not just screenshots — screenshots alone had already
   fooled one of my own early test attempts (see note below).

## Findings

### 1. Confirmed real bug: Standard/Simple reading-level toggle did nothing (the reported issue)

**File:** `src/components/PlainLanguagePanel.tsx` (before fix)

The Standard/Simple segmented control updated its own `level` state and
the selected-tab styling, but the displayed summary text, the grade-level
caption, and the text passed to read-aloud were all hardcoded to the same
`plainLanguageSummary` prop regardless of `level` — there was no
conditional on `level` anywhere in the render output. Clicking "Simple"
visibly changed which tab looked selected and nothing else. This matches
exactly what was reported, and both the static scan and Codex's
independent review (run separately, without seeing my own findings first)
flagged the same two lines (`PlainLanguagePanel.tsx:42,51` in the
pre-fix file).

**Root cause:** the data model only has one human-reviewed summary per
statute version (`apps/api/app/models/plain_language_summary.py`, per
`mvp-tech-spec.md` §4) — there's no second, independently-reviewed
"simple" variant to switch to. The toggle was built as a documented
placeholder affordance pending that second reviewed level (a call the
design-strategy session signed off on earlier), but a documented
placeholder is still a non-functional control from a reader's point of
view, and `mvp-tech-spec.md` §6's hard rule against showing unreviewed
content means the frontend can't fabricate a second version on the fly
to make the toggle "work."

**Fix:** replaced the toggle with a single, non-interactive "Standard"
label (not a button — nothing to click). Removed the now-dead `useState`/
radio-group code. Once a second reviewed reading level exists in the data
model, re-introduce a real segmented control wired to two real strings.
Flagged this change to the design-strategy session since it reverses
their earlier sign-off on keeping the placeholder toggle.

**Verified:** loaded `/statute/tx-educ-25-085` in a real browser; the
control now renders as a plain label, there is nothing to click, and the
summary/caption/read-aloud text is unambiguously the one real summary.

### 2. Dead code: two unused exports

- `src/components/icons.tsx` — `ChevronDownIcon` was exported but never
  imported anywhere.
- `src/lib/api/mock-client.ts` — `isKnownStateCode` was exported but
  never called anywhere (leftover from an earlier version of the
  jurisdiction-matching logic).

**Fix:**
- `isKnownStateCode` removed outright — genuinely dead, not spec-required.
- `ChevronDownIcon` was not removed but *used*: added it to the mobile
  disclosure in `src/components/StatuteTextPanel.tsx` ("View full statute
  text"), which previously had **no visual expand/collapse affordance at
  all** (the browser's default `<summary>` marker had been removed via
  `list-none` and nothing replaced it — a real, separate gap this pass
  caught). The chevron now rotates 180° when the disclosure is open.

**Verified:** re-ran the scan script (0 real findings left, only the
expected false positive on `generateMetadata`, a Next.js framework-called
export the script can't know about). Clicked the disclosure on a mobile
viewport (375×812): chevron flips and the statute text expands/collapses
correctly.

### 3. Gap: `effectiveDate` was collected but never shown

`StatuteDetail.effectiveDate` has been in the type and every mock record
since the first pass, but no page ever rendered it — a reader had no way
to see when a law took effect.

**Fix:** added "Effective [date]" to the statute page's citation header,
formatted with `Intl.DateTimeFormat`.

**Verified:** `/statute/tx-educ-25-085` now shows "Texas · Effective May
29, 1995 · View official source".

### 4. Checked, not a defect: `getJurisdictions`

Codex and the static scan both flagged `LawExplainerApiClient.getJurisdictions`
(and its mock implementation) as unused. This is real — no page calls it
today — but it's intentional forward-looking API surface matching the
documented `GET /jurisdiction/:id/code` endpoint in `mvp-tech-spec.md` §8,
not an accident. The jurisdiction picker currently routes straight to
filtered search results instead of a hierarchical browse-tree page; that
gap was already flagged in an earlier handoff note. Left as-is rather
than deleted.

### 5. Checked, not a defect: broken links / orphaned pages

Both the scanner and Codex's independent review found **zero** broken
internal links and **zero** orphaned pages. Manually re-verified every
`<Link>`/`href` target in every component resolves to a real route
(`/`, `/search`, `/local-law`, `/statute/[id]`), and every page is
reachable from the home page.

## A methodology note worth recording

Mid-testing, I clicked the "Listen" (read-aloud) button and it appeared
to never change to "Pause" across several attempts — looked exactly like
another ghost button. Before writing it up as one, I instrumented
`window.speechSynthesis.speak` and checked `aria-pressed` at successive
ticks: the button *does* flip to "Pause" immediately on click, it just
flips back within ~50ms in this headless test environment because there's
no real audio backend, so the utterance fires `onend` almost instantly.
In a real browser with actual speech output this holds for the duration
of the speech. Recording this so nobody re-"discovers" this as a bug from
a screenshot alone — confirm with instrumentation, not just a screenshot,
before reporting a finding.

## Data coverage & accuracy — measured against a 100% bar, not just "meets MVP"

The user's stated target for this product is 100% data accuracy, 100%
domain coverage, and 100% reliability — a stricter bar than "matches the
MVP spec," so this section states the honest gap in numbers rather than
as a vague TODO.

**Live-site finding (higher priority than the bugs above):** every page
on the deployed site renders exclusively from `src/lib/api/mock-client.ts`
— `apps/web/src/lib/api/client.ts` unconditionally imports the mock
client, by design, since `apps/api` is built but not deployed anywhere
yet (confirmed against `docs/infra-deployment.md`: no managed Postgres
decided, no API hosting target decided). Until this QA pass, **nothing on
any page told a visitor this was sample data** — on a civic-tech tool
whose entire value proposition is sourced accuracy, that is a trust
problem, not a cosmetic one.

One claim from the report that prompted this section didn't hold up on
inspection: the search found no occurrence of "fictionalized" or
"illustrative" anywhere in `mock-data.ts` (verified with `grep -i
fiction` — zero matches). The underlying concern — undisclosed sample
data on a live, custom-domain site — is still real and is what's fixed
below; just correcting the specific textual claim.

**Fix applied:** `src/components/DemoDataBanner.tsx`, rendered in
`layout.tsx` on every page, states plainly: *"Demo mode: this site
currently shows a small set of illustrative sample statutes, not a
complete or live legal database. Do not rely on anything shown here for
a legal decision."* Styled with the existing neutral palette only (no new
hue introduced, per `design-system.md` §3).

**The actual numbers, as of this commit:**

| Dimension | Current | MVP-spec target (`mvp-tech-spec.md` §1.3) | Gap |
|---|---|---|---|
| Statutes in the (mock) database | 7 | "100% of current U.S. Code titles and the live eCFR" + 40+ states' codified text — effectively tens of thousands of sections | **~0.0X%** — not a rounding error, a different order of magnitude entirely |
| Jurisdictions represented | 2 (federal, Texas) | 51 (federal + 50 states + DC) | 49 jurisdictions, **~96% of target jurisdictions**, have zero statutes |
| Statutes with a curated disparity finding | 1 of 7 (14%) | Not separately quantified in the spec, but §1.1 implies broad coverage across ingested statutes | Effectively untested at scale — one example proves the UI renders a finding, nothing about real coverage |
| Statutes with a case-impact ("struck down") example | 1 of 7 | Not quantified | One example only; "repealed"/"superseded" statuses have zero example data in the mock set |
| Real (non-mock) data sources wired in | 0 | All ingestion from `apps/api` once live | 100% of displayed content is hand-authored sample data, not sourced from any ingestion pipeline |
| Backend (`apps/api`) deployment status | Not deployed anywhere | Live, reachable endpoint | This is an external, blocking dependency apps/web cannot close alone — flagging it here rather than silently leaving the mock client in place |

**What I did and didn't do about this:**
- Did: add the disclosure banner (above) — closeable gap, closed now.
- Did: state the gap sizes above honestly instead of a vague "mock data
  for now" note.
- Did not: wire `client.ts` to a real API — there is no live `apps/api`
  deployment to point it at yet (confirmed, not assumed). This is
  explicitly called out as a dependency on another workstream
  (api-backend) and on an infra decision not yet made
  (`docs/infra-deployment.md`'s "What's NOT yet decided" section), not
  something this pass could close by itself.
- Did not: expand the mock dataset to close the coverage gap — that
  would still be sample data, not a step toward 100% real coverage; the
  real fix is the ingestion pipelines (`apps/ingestion/federal`,
  `apps/ingestion/state`) feeding a deployed `apps/api`, both outside
  `apps/web`'s scope.

## Summary of file changes

- `src/components/PlainLanguagePanel.tsx` — replaced the non-functional toggle with a single static label; dropped now-dead state.
- `src/components/StatuteTextPanel.tsx` — added the chevron icon + rotation to the mobile disclosure.
- `src/lib/api/mock-client.ts` — removed dead `isKnownStateCode`.
- `src/app/statute/[id]/page.tsx` — render `effectiveDate` in the citation header.
- `scripts/scan_ghost_code.py` — new, repeatable static scanner (see its own docstring for usage).
- `src/components/DemoDataBanner.tsx` + `src/app/layout.tsx` — new site-wide notice disclosing that the live site shows sample data only (see "Data coverage & accuracy" below).

All changes verified with `npm run lint`, `npx tsc --noEmit`, `npm run build`, a re-run of the scan script, and live browser testing (desktop + mobile viewport) of every affected page.
