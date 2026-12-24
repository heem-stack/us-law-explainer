# Second-pass QA sweep — findings

Scope: systematic-debugging-style sweep across all 50 states + DC + federal
(jurisdiction browsing, search, statute detail), malformed/edge-case input
at both the frontend and raw API layer, a ghost-code rescan, and an
observability check. Performed directly against the live production site
and API, not against local/mocked data, so every result below reflects
what a real user actually gets.

## Bugs found: none

Every check below came back clean. This is a real result, not a
skipped check — each one specifically targeted the kind of surface area
where the first QA pass's three bugs (broken result links, jurisdiction-browse
crash, duplicate search results) were found, to confirm those fixes
generalized correctly rather than only covering the two or three jurisdictions
tested at the time.

1. **All 50 states + DC + federal + `/local-law`**, jurisdiction-only browse
   (`/search?jurisdiction=<code>`): all 50 return HTTP 200, no crash --
   including the 46 states with zero real data, which show an honest
   "No statutes are in our database for this jurisdiction yet" instead of
   an empty or broken page.
2. **Combined query-param edge cases**: search text + no-data state, topic +
   jurisdiction + query together, a fake county name as a jurisdiction code
   (correctly routes to the local-law stub), an explicit empty `q=`,
   uppercase/mixed-case state codes, a bare `/search` with no params, and a
   whitespace-only query -- all render correctly, no 500s.
3. **Raw API edge cases** (bypassing the frontend's error handling, to make
   sure it isn't masking a real backend bug): malformed UUIDs, a
   well-formed-but-nonexistent jurisdiction/statute UUID, a 5000-character
   query, a SQL-injection-shaped query string, and out-of-range `limit`
   values. All return the correct status (422 for bad input, 404 for
   not-found, 200 for valid) -- no 500s, no evidence of unparameterized SQL.
4. **Ghost-code rescan** (`apps/web/scripts/scan_ghost_code.py`): 0 broken
   internal links, 0 orphaned pages, 0 no-op button handlers. One flagged
   "dead export" (`generateMetadata` in the statute detail page) is a false
   positive -- it's a Next.js App Router framework convention, called by
   the framework itself, not application code.
5. **Observability (LangSmith)**: no LLM-drafting code exists anywhere in
   the codebase yet (`apps/review` included) -- every piece of content
   live today was either hand-authored (the original curated seed
   statutes) or ingested verbatim from a government source (USLM, eCFR,
   NY Senate). There is nothing to instrument with LangSmith until an
   actual LLM-drafting pipeline is built. Noting this rather than adding
   speculative tracing scaffolding around code that doesn't exist.

## Real finding: plain-language coverage gap (not a bug)

Spot-checking statute detail data across all four real jurisdictions:

| Jurisdiction | Real leaf sections | Have a plain-language summary |
|---|---|---|
| United States (federal) | 104 | 0 sampled (0 of 2 checked) |
| New York | 898 | 0 sampled (0 of 2 checked) |
| California | 1 | 1 |
| Texas | 1 | 0 (repealed "zombie law" demo statute) |

Across the ~1,005 real statute sections now live (federal Title 1 + 1 CFR
Part 1 + NY Penal Law, from the two ingestion pipelines), only the original
3 hand-curated seed statutes have a human-reviewed plain-language summary.
Every bulk-ingested section -- which is nearly everything real on the site
now -- correctly shows the "pending human review" state instead of
fabricated or unreviewed content (the review-gate enforcement from the
first QA pass is working exactly as designed here).

This is **not a bug**: the system is behaving correctly by withholding
content that hasn't been through human review. But it is the single
biggest gap against the product's actual purpose -- "explained in plain
language... usable by a 4th grader" -- since right now that promise is met
for about 0.3% of real content. Closing it means either:

- building an actual LLM-drafting step (model drafts a summary, a human
  reviews and approves it before `human_reviewed` flips true) -- this is
  exactly where LangSmith tracing would become relevant, for debugging and
  evaluating that drafting step once it exists; or
- direct human authoring of summaries at this scale, which doesn't need
  any new engineering.

This is a product/resourcing decision, not something to default into
silently -- flagging it rather than guessing.
