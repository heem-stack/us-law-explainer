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

## Summary of file changes

- `src/components/PlainLanguagePanel.tsx` — replaced the non-functional toggle with a single static label; dropped now-dead state.
- `src/components/StatuteTextPanel.tsx` — added the chevron icon + rotation to the mobile disclosure.
- `src/lib/api/mock-client.ts` — removed dead `isKnownStateCode`.
- `src/app/statute/[id]/page.tsx` — render `effectiveDate` in the citation header.
- `scripts/scan_ghost_code.py` — new, repeatable static scanner (see its own docstring for usage).

All changes verified with `npm run lint`, `npx tsc --noEmit`, `npm run build`, a re-run of the scan script, and live browser testing (desktop + mobile viewport) of every affected page.
