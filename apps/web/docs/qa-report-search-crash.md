# apps/web: fix search-page crash on jurisdiction/topic browsing

Follow-up to `qa-report-ghost-code.md`, after `apps/api` went live
(Railway) and `src/lib/api/real-client.ts` started serving real data.
Triggered by a live-site report: clicking any state or "Federal law" link
on the home page (no search text, e.g. `/search?jurisdiction=ca`) crashed
with a 500 and a React error. Fixed and tested against the real deployed
API (`NEXT_PUBLIC_API_BASE_URL` in `.env.local`), not just mock data —
every scenario below was exercised live against the real backend.

## Root cause (confirmed, not assumed)

`src/app/search/page.tsx` always called `apiClient.search(query, ...)`,
even with an empty `query`. The real backend's `GET /search` requires
`q` with `min_length=1` (`apps/api/app/routes/search.py`) and returns a
422 for an empty one; `real-client.ts`'s `fetchJson` throws on any
non-ok response; `SearchPage` is an async Server Component with nothing
catching that throw, so the whole page crashed. Verified by reading
`apps/api/app/routes/search.py` directly (confirms `min_length=1`) and
by reproducing the crash before the fix.

A second, related issue: the jurisdiction links pass a 2-letter code
(`ca`, `us`), but the real API's jurisdictions are UUIDs — there was no
code→UUID resolution anywhere in the frontend.

## Fixes

1. **Never call `search()` with an empty query.** Guarded in
   `real-client.ts` itself (returns an empty result instead of hitting the
   network) and restructured `search/page.tsx` so a jurisdiction-only or
   topic-only request takes a different path entirely (see below) rather
   than falling into the search call with nothing to search for.

2. **Jurisdiction-only browsing now uses the real code tree.** Added
   `getJurisdictionCode(jurisdictionId)` to `LawExplainerApiClient`
   (`GET /jurisdiction/:id/code`), implemented in both `real-client.ts`
   and `mock-client.ts` (a flat leaf-node approximation for local dev).
   A new `CodeTreeBrowser` component renders the resulting
   title/chapter/section hierarchy, linking leaf nodes to
   `/statute/{id}`. Chose this over flattening the tree into
   `StatuteCard`s + a second fetch per leaf (which `StatuteCard` has no
   data for anyway — no snippet/summary comes back from this endpoint) —
   rendering the real hierarchy is both less work and more faithful to
   "legal citation structure is kept, not simplified away"
   (`docs/design-system.md` §1).

3. **2-letter code → real jurisdiction UUID resolution.** `search/page.tsx`
   now calls `getJurisdictions()` and matches by `abbreviation`
   (case-insensitive) before calling either `getJurisdictionCode` or
   `search` with a jurisdiction filter. Works identically against mock
   data (`abbreviation: "US"/"TX"`) and real data (real UUIDs with the
   same field).

4. **Topic-only browsing (no query, no jurisdiction) no longer crashes
   either**, and no longer pretends to work: the live `/search` route
   doesn't accept a topic filter at all yet (confirmed by reading its
   signature — only `q` and `limit`). Rather than silently drop the topic
   or call `search("")`, this now shows an honest message: searching
   doesn't filter by topic yet, try a search term or browse by
   jurisdiction instead.

5. **Non-negotiable per the request: a Server Component awaiting a real
   API call must never let an uncaught error crash the page.** Wrapped
   every remaining `apiClient.search(...)` / `getJurisdictions()` /
   `getJurisdictionCode(...)` call on the search page in try/catch,
   falling back to a new `ApiErrorNotice` component (neutral styling, no
   new hue, consistent with `LocalLawStub`/`DemoDataBanner`) instead of a
   raw crash. `getStatute` in `real-client.ts` already caught its own
   fetch errors and returned `null` (→ Next's `notFound()`), so it was
   already crash-safe; verified this by reading it, not assumed.

## A real, additional bug found during live verification (not in the original report)

Testing the new jurisdiction-browse feature against real data surfaced a
second, independent bug: clicking into many real federal statute tree
leaves (e.g. `1 U.S.C. § 1`) showed "We couldn't find that page — doesn't
exist, or may have moved" — but the statute *does* exist; it just has
`plain_language_summary: null` (confirmed via a direct API call), meaning
it's correctly withheld per the hard review-gate rule in
`mvp-tech-spec.md` §6, not actually missing. The generic 404 copy
asserted something false in that case. Fixed with a route-scoped
`src/app/statute/[id]/not-found.tsx` whose copy is accurate either way
("either this isn't in our database, or it's still being reviewed") —
verified the site-wide 404 page is unaffected for genuinely unknown
routes.

## Verified against the real live backend, not just mock data

Ran the dev server with `.env.local`'s `NEXT_PUBLIC_API_BASE_URL`
pointing at the real Railway deployment and exercised every path live:

- `/search?jurisdiction=ca`, `=us`, `=tx`, `=ny` — all render real nested
  code trees, no crash (one of these 404'd on a cold Railway start on the
  first attempt and succeeded on retry — a transient network blip, not a
  bug; confirmed by curling the same endpoints directly and getting 200s
  both times).
- `/search?jurisdiction=xx` (not a real state) — still correctly shows
  the local-law stub.
- `/search?q=definitions` — real full-text search, real results.
- `/search?topic=voting` (no query, no jurisdiction) — honest "not
  available yet" message, no crash.
- `/statute/{real-uuid-with-no-summary}` — the new accurate 404 message.
- `/this-route-does-not-exist` — generic 404 page, unchanged.

## Observations for other workstreams (not fixed here, out of apps/web's scope)

- **Jurisdiction coverage is growing live.** `/jurisdictions` returned 3
  entries (US, CA, TX) on first check and 4 (+ NY) a few minutes later
  while this was being tested — other sessions are actively ingesting.
  Any "N jurisdictions covered" figure in a report is a snapshot, not a
  fixed fact; this doc doesn't restate the count from
  `qa-report-ghost-code.md` for that reason.
- **Search is slow against the real backend**: `/search?q=definitions`
  took ~8.2s, `/search?jurisdiction=ny` ~6.3s, in dev-server logs. Not an
  apps/web issue (it's the backend/DB round-trip), but worth flagging to
  api-backend if not already known.
- **A search-result snippet contained a literal `\n`** (not a line
  break) in its text: `"...Merger of certain definite...\\n sentences.\\n
  T..."`. Backend/ingestion text-extraction concern, not something
  apps/web should regex around client-side (that would mask a real data-
  quality issue rather than report it).

## Files changed

- `src/lib/api/types.ts` — new `CodeTreeNode` type, `getJurisdictionCode` added to the client interface.
- `src/lib/api/real-client.ts` — empty-query guard in `search`; new `getJurisdictionCode`.
- `src/lib/api/mock-client.ts` — `getJurisdictionCode` mock implementation.
- `src/app/search/page.tsx` — rewritten: browse-vs-search split, jurisdiction UUID resolution, try/catch around every API call, honest topic-only message.
- `src/components/CodeTreeBrowser.tsx` — new.
- `src/components/ApiErrorNotice.tsx` — new.
- `src/app/statute/[id]/not-found.tsx` — new, route-scoped.

All verified with `npm run lint`, `npx tsc --noEmit`, `npm run build`, and live browser testing against the real deployed API.
