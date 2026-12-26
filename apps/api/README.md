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

The seed data is made up, so the script only runs against a local database.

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
`statute_version` (append-only, versioned, with a source and a note of whether
its date is official), `law_source`, `law_coverage`, `law_search` (search index
rows, kept in step by triggers), `case_statute_impact`,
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

`GET /search` runs PostgreSQL full-text search over the current text of every
section. A citation or section number is answered alone; a federal citation we
do not hold finds nothing. Other questions run several steps (headings, chapter
names, reviewed summaries, whole text) and merge their rankings. Everyday words
are widened to the terms statutes use, and well-known federal laws come first
when no state is chosen: both lists are in `app/services/query.py`.

`scripts/check_search.py` asks questions with known answers and reports how
often the right law comes up. It needs the full set of laws.

Search by meaning (spec §5) adds laws that say it in other words. It uses a
small free model that ships with this API (`app/meaning_model`), so there is no
key, fee or outside service. After loading laws, `python scripts/build_meaning.py`
fills `law_meaning` (64 bytes a section); until then search works on words alone.
The older `statute_version.embedding` column is empty and unused.

## Endpoints

- `GET /search?q=...` or `GET /search?topic=voting|school|work|family|police`,
  with optional `jurisdiction`, `limit` and `offset` (up to 200). A topic is a
  curated query in `app/services/topics.py`. Each result carries its
  jurisdiction, status and verified court rulings; `has_more` says whether
  there is another page.
- `GET /jurisdictions`: every jurisdiction, with `has_laws` false where nothing
  is loaded yet.
- `GET /jurisdiction/:id/code?depth=1`: the top level of a code, or
  `?parent=<node id>` for what is inside one node, with `limit` and `offset`.
  Without either it returns the whole nested tree, for codes of up to 5,000
  nodes.
- `GET /statute/:id`: `:id` is a `code_node.id`. Returns the text, the
  human-reviewed summary or `null`, verified court rulings, disparity findings,
  the titles and chapters above it, and related laws. Related laws are read from
  the law's own words when it is opened (`app/services/references.py`): each law
  it cites that we hold. A title or chapter has
  `current_version: null`. `?version=<id>` returns an earlier version.
  Rulings recorded against an earlier version are kept and marked
  `applies_to_current_version: false`.
- `GET /statute/:id/history`: all versions, newest first.
- `GET /topics`: every topic with a page, in groups; `GET /topics/:slug`: the
  main law on it in each place, federal first. Names, groups, federal laws and
  the notes above some topics are in `app/services/topic_directory.py`; the
  state laws are those search puts first (`main_laws.json`).
- `GET /coverage`: what is held of each place's constitution, laws and
  regulations, and what is missing.

`stated_start` and `stated_end` are the days a law's own words give for the
whole section ("This section shall become operative on January 1, 2027"), read
each time it is shown (`app/services/in_force.py`). `same_citation` on
`/statute/:id` lists other sections printed under the same number.

A version's `effective_date` is the day the law took effect only when
`effective_date_basis` is `source`. When it is `as_of_copy` it is the day the
text was copied. Show `source.attribution` wherever the text is shown.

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

- Drop the unused `statute_version.embedding` column. Not in the same release that
  stopped reading it, because the old API still runs while a migration does.
- No rate limiting. Do it at the edge, not here: the website calls this API from
  its server, so a per-address limit would treat all readers as one.
- Alembic migration is hand-written (not autogenerated) to get exact
  control over the generated `tsvector` column, the `ivfflat` vector index,
  and extension setup; future schema changes should still use
  `alembic revision --autogenerate` for the diff and then be reviewed by
  hand given how much of this schema relies on Postgres-specific features
  autogenerate doesn't always get right (computed columns, custom index
  ops).
