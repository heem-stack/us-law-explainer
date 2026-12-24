# Backend API + Database Schema

Owns: PostgreSQL schema + migrations, the REST API, and hybrid search.

See `docs/mvp-tech-spec.md` §4 (schema), §5 (search), §6 (review/verification
data model), and §8 (API layer) for the full spec this workstream
implements. Stack: Python (FastAPI), PostgreSQL 16+ with the `pgvector`
extension, SQLAlchemy + Alembic.

## Local setup

```bash
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -e ".[dev]"   # Windows
# source .venv/bin/activate && pip install -e ".[dev]"  # macOS/Linux
```

Start Postgres with `pgvector` (any Postgres 16+ with the extension
installed works; this is the easiest local option):

```bash
docker run -d --name law_explainer_pg -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=law_explainer -p 5544:5432 pgvector/pgvector:pg16
```

Set `API_DATABASE_URL` (or edit the default in `app/config.py`) to point at
it, e.g.:

```
API_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5544/law_explainer
```

Run migrations, then seed fixture data:

```bash
alembic upgrade head
python scripts/seed.py
```

Run the API:

```bash
uvicorn app.main:app --reload
```

Run tests (needs the same migrated Postgres instance; each test runs in a
rolled-back transaction, so it's safe to run against a seeded database):

```bash
pytest
```

## Schema

Implements the tables from tech spec §4: `jurisdiction`, `code_node`,
`statute_version` (append-only, versioned, with a generated `tsvector`
column and a `pgvector` embedding column), `case_statute_impact`,
`plain_language_summary`, `demographic_impact_annotation`, and
`citation_edge`.

**Hard rule preserved in the schema and enforced in code** (see
`app/services/statutes.py`): `statute_version.status` (is this law "on the
books") and `case_statute_impact` (has a court struck it down) are
independent — a statute can be simultaneously `active` and have a
`human_verified` `struck_down_whole` impact row ("zombie law"). These never
collapse into a single status field. `tests/test_schema_constraints.py::
test_statute_can_be_simultaneously_active_and_struck_down` asserts this
directly.

## API-layer enforcement

Per spec §8, enforcement happens in the API layer, not just the UI:

- `GET /statute/:id` only ever returns a `plain_language_summary` where
  `human_reviewed = true`.
- `GET /statute/:id` only ever returns `case_statute_impact` rows where
  `verification_status = 'human_verified'`.
- Hybrid search results only ever surface a `plain_language_summary` under
  the same filter.

This is enforced centrally in `app/services/statutes.py` and
`app/services/search.py`, not at the route layer, so no future route can
accidentally bypass it. `tests/test_enforcement.py` builds fixtures with
both reviewed/verified and unreviewed/unverified rows for the same statute
and asserts the unreviewed ones never appear in the API response (checking
both the parsed JSON and the raw response body text).

## Search

`GET /search?q=...` implements hybrid search per spec §5: PostgreSQL
`tsvector`/`tsquery` keyword search plus `pgvector` cosine-similarity
semantic search, combined via Reciprocal Rank Fusion at the API layer (see
`app/services/search.py`). No separate search engine is stood up, matching
the spec's reasoning that Postgres is sufficient at MVP (federal + 50
states) scale.

**Known gap / follow-up:** `app/services/embeddings.py` generates a
deterministic *pseudo*-embedding for query text — there is no real
embedding model wired up yet, since model selection and embedding
generation at ingestion time is shared ground with the ingestion
workstreams. Swap `embed_query()` for a real call to whatever embedding
model produces `statute_version.embedding` before this is used against real
ingested data. Keyword search is fully real; only the semantic half of RRF
is a placeholder today.

## Endpoints

- `GET /search?q=...&limit=20`
- `GET /jurisdiction/:id/code` — nested browse tree for a jurisdiction
- `GET /statute/:id` — `:id` is a `code_node.id`; returns the current
  statute version, its human-reviewed summary (or `null`), human-verified
  judicial treatment, and demographic impact annotations
- `GET /statute/:id/history` — all versions of a code node, newest first

## Design-review pass

Checked this design against the `python-backend-architecture`,
`data-architecture-and-engineering`, and `software-architecture-mastery`
references after the initial build:

- **Service-layer placement**: confirmed — orchestration/business rules
  (the enforcement filter) belong in `app/services/`, not in route
  handlers or buried in the ORM layer; routes stay thin adapters. This
  matches the "introduce a service layer once business rules creep into
  controllers" guidance, which the enforcement rule genuinely is.
- **`statute_version` versioning**: confirmed as a sound Type-2-SCD-style
  pattern (new row + `effective_date`/`end_date`, append-only) for a
  temporal, audit-relevant record — no change needed.
- **Architecture style**: confirmed a single-quantum layered (n-tier)
  monolith is the right call at this scale/stage — no case yet for
  Repository/UoW ceremony or a distributed style.
- **Two fixes applied as a result**:
  1. Search now uses `websearch_to_tsquery` instead of `plainto_tsquery` —
     it never raises on malformed/Google-style input (quotes, `-exclude`,
     `OR`), the documented right default for a user-facing search box.
  2. Added migration `0002` indexing `jurisdiction.parent_id` — Postgres
     never auto-indexes the referencing side of a foreign key, and this
     column backs jurisdiction-tree parent lookups.

## What's left for a follow-up pass

- **Reading-level toggle has no second summary to render.** `apps/web`'s
  §7.3 "Standard"/"Simple" reading-level toggle is live, but
  `plain_language_summary` (as specced in §4) carries exactly one
  `summary_text` per statute version — there's no reading-grade dimension
  in the schema, so both toggle states currently render the same text.
  Fixing this is a real schema/spec change (e.g. a `reading_level` column
  + a uniqueness constraint per `(statute_version_id, reading_level)`, or
  a separate table), and it has knock-on effects for the plain-language
  review pipeline (§6.1 — a second reading level means a second
  human-review pass per statute) and the ingestion workstreams that would
  need to generate it. Flagged by the web-frontend session; deliberately
  not implemented speculatively here since it's a cross-workstream
  decision, not just an apps/api one.
- Real embedding model integration (see above).
- `citation_edge` has no dedicated endpoint yet (spec doesn't require one
  for MVP's `/search`, `/jurisdiction/:id/code`, `/statute/:id`,
  `/statute/:id/history` surface, but "what cites this" is mentioned in the
  architecture overview).
- No pagination on `/jurisdiction/:id/code` — fine at MVP scale (one
  jurisdiction's code tree), revisit if a jurisdiction's tree gets huge.
- No auth/rate-limiting layer — out of scope for this workstream's ticket,
  but needed before public launch.
- Alembic migration is hand-written (not autogenerated) to get exact
  control over the generated `tsvector` column, the `ivfflat` vector index,
  and extension setup; future schema changes should still use
  `alembic revision --autogenerate` for the diff and then be reviewed by
  hand given how much of this schema relies on Postgres-specific features
  autogenerate doesn't always get right (computed columns, custom index
  ops).
