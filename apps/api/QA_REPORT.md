# apps/api QA pass — gap analysis + remediation

Date: 2026-12-23. Scope: full read of every file in `apps/api` (32 files:
`app/`, `alembic/`, `scripts/`, `tests/`), checked against
`docs/mvp-tech-spec.md` §4 (schema), §5 (search), §6 (review/verification),
§8 (API layer), plus an independent cross-check via `codex exec` against
the same spec sections.

## Method

1. Read every file in full (not a skim).
2. Ran `ruff check` (F401/F821/B008) over `app/` and `scripts/` to catch
   dead imports and obvious static-analysis issues mechanically rather
   than relying only on manual read-through.
3. Ran an independent review via Codex (`codex exec`, gpt-6-astra) against
   the same spec sections, with an explicit instruction to hunt for any
   code path that could bypass the human_reviewed /
   verification_status='human_verified' enforcement rule, since that's
   the system's highest-stakes invariant.
4. Compared Codex's findings against my own manual + ruff findings.
   Agreement: no reachable enforcement bypass in the live API routes
   today, but duplicated (though currently equivalent) filter logic
   between `services/search.py` and `services/statutes.py` — both reviews
   independently flagged this as a latent risk. Fixed first, as the
   highest-priority item.
5. Fixed every finding both reviews agreed was real and in-scope for
   `apps/api`. Re-ran the full test suite after each individual fix (not
   just once at the end) — see commit history on this branch for the
   step-by-step sequence.

## Enforcement-rule re-verification (the highest-stakes check)

**Result: no bypass found, before or after this pass.** Both `/statute/:id`
and `/search` funnel through the same two filtered queries in
`app/services/statutes.py` (`get_reviewed_summary`,
`get_verified_judicial_treatment`) — `search.py` previously re-implemented
its own copy of the summary filter instead of calling the shared function.
It was *currently* equivalent (same WHERE clause), not an actual bypass,
but two independent copies of a correctness-critical filter is exactly the
shape of bug that turns into a bypass the next time only one copy gets
updated. **Fixed**: `search.py` now calls `get_reviewed_summary` directly;
there is exactly one place in the codebase that decides whether a summary
is fit to show a user. `/statute/:id/history` and
`/jurisdiction/:id/code` don't serialize summaries or judicial-impact rows
at all, so there was never a path through them.

## Findings and fixes

| # | Finding | Severity | Fix |
|---|---|---|---|
| 1 | `services/search.py` re-implemented the `human_reviewed` filter instead of reusing `services/statutes.get_reviewed_summary` — duplicated enforcement logic, a latent bypass risk if the two copies ever diverge. | High (hardening) | Reuse the single shared function. `tests/test_enforcement.py` already covered the behavior; no new test needed, just removed the duplication. |
| 2 | `GET /statute/:id` never returned the statute's actual text — spec §8 explicitly requires "current text", but `StatuteVersionSummaryOut` omitted `raw_text` entirely. | High (spec gap) | Added `raw_text` to the response schema. New test: `test_statute_detail_includes_full_current_text`. |
| 3 | Keyword search (`search_tsv`) only indexes `statute_version.raw_text`; `code_node.citation` was never searchable. Spec §5 explicitly requires search "tuned for exact citation lookup (e.g., '18 U.S.C. § 1001')" — a citation-only query previously only matched if that exact string happened to appear in the statute's prose, which it usually doesn't. | High (spec gap) | Added a third ranked list (`_citation_ranked`, ILIKE match against `code_node.citation`, exact match ranked first) merged into the existing RRF fusion alongside keyword and semantic results. Did **not** add `code_node.citation` into the generated `search_tsv` column — Postgres generated columns can't reference another table, and denormalizing citation onto `statute_version` would be a schema change other ingestion workstreams are already writing against; a separate ranked list avoids that risk entirely. New test: `test_search_matches_by_citation_even_when_absent_from_raw_text`. |
| 4 | `demographic_impact_annotation.population_studied` was nullable, but spec §6.3 says "every record requires source_name, source_url, source_year, and population_studied" — and a comment in `services/statutes.py` incorrectly claimed this was already enforced at write time. | High (spec gap + false comment) | New migration `0003` makes the column `NOT NULL`; model and Pydantic schema updated to match; comment corrected. New test: `test_demographic_impact_annotation_requires_population_studied`. |
| 5 | `JurisdictionOut` was a dead schema — no route ever returned it, so a client had no way to enumerate jurisdictions (federal + 50 states + DC) to build the "Browse by jurisdiction" feature from spec §1.1. | Medium (dead code / functional gap) | Added `GET /jurisdictions`. New test: `test_list_jurisdictions_returns_all_jurisdictions`. |
| 6 | Unused imports: `sqlalchemy.String` in `models/jurisdiction.py`, `CodeNode` in `services/statutes.py`. | Low (lint) | Removed. `ruff check --select F401` now clean. |
| 7 | `jurisdiction.parent_id` had no index — the referencing side of a foreign key is never auto-indexed by Postgres. | Low (caught in an earlier design-review pass this session, included here for completeness) | Migration `0002` (already committed before this QA pass). |

## Findings investigated and deliberately NOT changed

- **`citation_edge` has no API route** (Codex finding #7, also already
  listed as a known gap in the README before this pass). The table is
  populated and the model exists, but no route reads it. Spec §8's
  explicit endpoint list (`/search`, `/jurisdiction/:id/code`,
  `/statute/:id`, `/statute/:id/history`) does not include a citation-graph
  endpoint — only the architecture overview's prose mentions "what cites
  this" as a future capability. Rather than invent an endpoint shape the
  spec doesn't actually specify (response format, whether it's inbound,
  outbound, or both, pagination), left as the already-documented
  follow-up item in `README.md`. This is a judgment call, flagged for
  whoever scopes the next spec revision.
- **Semantic search uses a placeholder embedding function** (Codex finding
  #2). Already disclosed prominently in `README.md` before this pass as a
  known limitation, not something hidden — not a new finding. No change
  needed beyond what was already documented; real fix requires an actual
  embedding-model integration decision, which is a cross-workstream
  question (what model, where it runs), not something to pick unilaterally
  in a QA pass.
- **Plain-language drafting/review workflow and legal-status verification
  workflow are not implemented in apps/api** (Codex findings #5 and #6).
  This is out of scope for apps/api by design: this workstream owns the
  schema, migrations, and REST API with enforcement at the read path. The
  LLM drafting job (§6.1 step 1) and the human review/edit/approve tooling
  (§6.1 steps 2–3, §6.2) belong to the ingestion and review-tooling
  workstreams respectively (per this project's workstream split), not to
  this ticket. Confirmed this is the project's intended division of
  labor, not a gap in apps/api's own scope.

## Verification

Every fix above was followed by a full `pytest` run before moving to the
next fix (not batched at the end):

```
25 passed  (baseline, before this QA pass)
25 passed  (after fix 1: dedupe enforcement filter)
25 passed  (after fix 2: raw_text in statute detail)
26 passed  (after adding the raw_text regression test)
26 passed  (after fix 3: population_studied NOT NULL + comment fix)
27 passed  (after adding the population_studied constraint test)
28 passed  (after fix 4: citation search)
29 passed  (after fix 5: GET /jurisdictions)
29 passed  (final full run)
```

Also re-ran `alembic upgrade head` after each schema-affecting migration
(`0002`, `0003`) against a live Postgres+pgvector instance, and did a
manual end-to-end smoke test after all fixes: truncated and re-seeded the
dev database, then exercised `GET /jurisdictions`, `GET /statute/:id`
(confirmed `raw_text` present), and `GET /search?q=18 U.S.C. § 1001`
(confirmed citation match surfaces correctly) against the live app.

`ruff check app scripts --select F,B` has zero genuine findings remaining
(the F821 "undefined name" hits on SQLAlchemy string-based relationship
type annotations, and the B008 `Depends()`-in-default-argument hits, are
both false positives against idiomatic, working SQLAlchemy 2.0 / FastAPI
patterns — verified by the fact that relationship traversal and dependency
injection both work correctly in the test suite).

## Addendum: deployment-readiness (apps/api was never deployed anywhere reachable)

A project-wide finding surfaced that `usalawexplained.com` renders
hardcoded mock data because `apps/api` has never been deployed, so
`apps/web` has nothing real to call. In response:

- **Found a real gap**: there was no CORS configuration at all. Even once
  deployed, every browser request from the deployed frontend's origin
  would have been silently blocked — indistinguishable from "the API is
  down" from the frontend's point of view. Fixed: configurable
  `API_ALLOWED_ORIGINS` + `CORSMiddleware`, restricted to `GET` (the only
  method this API exposes). Verified both that an allowed origin gets a
  CORS header back and a disallowed one doesn't.
- **Added a `Dockerfile`** and `.dockerignore`, then built and ran the
  actual image end-to-end — a real container, on a real Docker network,
  talking to the real Postgres+pgvector container over the network (not
  localhost), exercised with real `curl` HTTP requests (not the in-process
  `TestClient`): `/health`, `/jurisdictions`, and a citation search all
  returned correct data. `alembic upgrade head` (the image's boot command)
  correctly no-opped against an already-current database, confirming it's
  safe to run on every deploy.
- **Documented the deployment path** in `DEPLOYMENT.md`: container-host
  options (Fly.io/Railway), managed-Postgres options with pgvector support
  (Supabase/Neon), the required env vars, and deploy steps. Checked (read
  only, via this environment's Supabase MCP connector) whether a Supabase
  project already exists for this app — it doesn't; the account has ~9
  unrelated projects. Did not create one, or provision any other cloud
  resource — that's a real, billable/account-affecting action outside
  this QA pass's remit, left for the team to decide and execute.
