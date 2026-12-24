# apps/review -- editorial review tool

Internal admin tool for the US Law Explainer. **Not the public-facing product.**
This is the legal-risk control plane described in `docs/mvp-tech-spec.md` §6: the
only place in the system allowed to flip `plain_language_summary.human_reviewed`
to `true` or `case_statute_impact.verification_status` to `'human_verified'`.

See `docs/mvp-tech-spec.md` §6/§11 and `docs/research-report.md` for the full
product context. `app/models.py` mirrors the live schema owned by
`apps/api/app/models/*` -- see that directory for the actual DDL/migrations.

## Three queues

1. **Plain-language review** (`/review/plain-language`) -- lists
   `plain_language_summary` rows with `human_reviewed = false`, shows the
   original statute text next to the LLM draft and a **from-scratch Flesch-Kincaid
   grade-level score** (`app/services/flesch_kincaid.py` -- no third-party scoring
   library), and lets an editor edit/approve/reject. Only "approve" sets
   `human_reviewed = true`.

2. **Legal-status verification** (`/review/legal-status`) -- lists
   `case_statute_impact` rows with `verification_status = 'ai_candidate'`, calls
   the Free Law Project's CourtListener citation-lookup API
   (`app/services/courtlistener.py`) to confirm the cited case exists, and shows
   the editor a link to the actual opinion so they can separately judge whether
   the case supports the claimed `impact_type` -- that second judgment is never
   automated. A human "verify" action is refused (HTTP 422) unless the citation
   existence check passes in that same request; only that action sets
   `verification_status = 'human_verified'`.

3. **Curated disparity loader** (`/review/disparity`) -- a form and a bulk
   YAML/JSON file-upload form (both reachable from `/review/disparity`) for
   editorial staff to add `demographic_impact_annotation` rows by hand.
   `source_name`, `source_url`, `source_year`, and `population_studied` are
   enforced as required at the Pydantic validation layer
   (`app/schemas.py::DemographicAnnotationCreate`), not merely nullable
   columns. **No AI-generated disparity claim is ever accepted here** -- there is
   no code path in this app that writes to this table except a human-submitted
   form or a human-reviewed import file.

## Running locally

```bash
pip install -r requirements.txt
cp .env.example .env            # defaults to a local sqlite file
python -m seed.seed_data         # creates tables + loads demo data (sqlite only)
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/review/plain-language.

Point `DATABASE_URL` in `.env` at the real shared Postgres instance (the one
`apps/api`'s migrations create) to review real ingested data; `app/models.py`
must never run migrations against it -- `Base.metadata.create_all()` is only
ever called from `seed/seed_data.py` against a local sqlite file.

## Tests

```bash
python -m pytest tests/ -v
```

`tests/test_gates.py` is the most important file in this app: it asserts, against
a real FastAPI app and a real (sqlite) database, that there is no code path other
than the explicit human-review action that can set `human_reviewed = true` or
`verification_status = 'human_verified'` -- including that a "save edit" or
"reject" action never flips either flag, and that "verify" is refused whenever
CourtListener cannot confirm the citation exists (whether because no API token is
configured or because the lookup itself returns not-found).

`tests/test_schema_drift.py` guards the schema mirror described above: it
statically parses `apps/api/app/models/*.py` with `ast` (no import -- avoids
both a runtime coupling to apps/api and a `app`-package name collision
between the two services) and asserts the column set and CHECK-constraint
enum values match `app/models.py`. It will not catch a column that silently
changed type without changing name, but it does catch the far more common
drift: a renamed/added/removed column or a changed enum value.

## LLM call instrumentation

`app/services/llm_tracing.py` wraps LLM-drafting calls with LangSmith's
`@traceable` decorator (see `app/services/llm_drafting.py` for the reference
shape an ingestion pipeline should copy) so the team can trace/debug the
drafting pipeline later. Tracing is strictly opt-in (`LANGSMITH_TRACING=true`
in `.env`) and a soft dependency: if langsmith isn't installed or configured,
drafting functions run exactly as if undecorated. Tracing is never load-bearing
for the safety gate -- that gate is the `human_reviewed` /
`verification_status` columns, enforced in `app/routers/*.py` and (per
`mvp-tech-spec.md` §8) independently again at the public API layer.

## Visual design

`app/templates/` follows `docs/design-system.md` §6.7 ("Review-tooling
components (internal only)"): the neutral/accent palette and type scale from
§3-4, the destructive-button treatment from §6.1 for "Reject" buttons, and
dedicated pill components for citation-match state
(`.pill-citation-found/-notfound/-ambiguous/-unknown`) and candidate review
state (`.pill-review-candidate/-verified/-rejected`) -- all using their own
hex values, never the end-user legal-status badge's reserved green/gray/red
(§3.3), per §6.7's own framing: a screenshot of either surface should never
be mistaken for the other. No emojis or AI-chatbot visual language anywhere.

Not yet implemented: §6.7's "model confidence display" (High/Medium/Low text
label) -- `case_statute_impact` has no confidence column to render, so there
is nothing to show yet; add one if/when the drafting pipeline starts
producing a confidence signal worth surfacing.

## Known gaps / follow-up work

CourtListener's free tier is 125 req/day, far too low for bulk use, so the
"re-check at sign-off time" behavior in `app/routers/legal_status.py` will
need either a Free Law Project membership/commercial agreement or a caching
layer before this scales past a handful of reviews per day. The
`case_statute_impact` schema also has no dedicated field for a verbatim
holding excerpt -- the detail page links out to the live opinion instead,
which is a weaker UI than pasting the holding text inline; worth adding a
column for that if ingestion can supply it. `app/services/courtlistener.py`'s
parsing of CourtListener's citation-lookup response shape (`citations[].clusters[]`
with `id`/`case_name`/`absolute_url`) is based on documentation, not a live
API response -- it should be verified against a real call before launch.

See `docs/apps-review-gap-analysis.md` for the full findings+fixes report
from the project-wide QA pass (schema-mutation gate audit, dead/ghost code
hunt, and every bug found and fixed).
