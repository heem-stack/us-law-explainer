# drafting

Implements the missing piece of the plain-language drafting pipeline
(`mvp-tech-spec.md` §6.1 steps 1-2): calls the Claude API to draft a
plain-language summary of a statute's current text, self-checks it against
the 4th-6th grade Flesch-Kincaid band, and inserts `plain_language_summary`
rows with `human_reviewed = false` for `apps/review`'s existing editorial
queue (`apps/review/app/routers/plain_language.py`) to pick up.

**This package never sets `human_reviewed = true`.** That is the human
reviewer's action alone, via `apps/review`'s "approve" button. Nothing here
changes `apps/review`.

## What's here

- `src/drafting/llm_drafting.py` -- the real Claude API call. Implements
  `apps/review/app/services/llm_drafting.py`'s documented placeholder
  (`draft_plain_language_summary`), which explicitly defers the real
  implementation to whichever package owns ingestion.
- `src/drafting/llm_tracing.py` -- a **documented copy** (not an import) of
  `apps/review/app/services/llm_tracing.py`'s `@traceable_llm_call`
  decorator. See that file's docstring for why: `apps/review` isn't an
  installable package, and its tracing module is coupled to `apps/review`'s
  own config singleton/`.env`. Keep the two in sync by hand if either
  changes.
- `src/drafting/flesch_kincaid_source.py` -- a genuine **import** (not a
  copy) of `apps/review/app/services/flesch_kincaid.py`'s scorer, via a
  sys.path addition relative to this monorepo's layout. That module has no
  config coupling, so importing it avoids duplicating real scoring logic.
- `src/drafting/selection.py` -- the row-selection query: every *current*
  (`end_date IS NULL`) `statute_version` with no `plain_language_summary`
  row yet.
- `src/drafting/batch.py` -- ties it together: query, draft, insert. Has a
  `--limit` flag for the pilot batch and a `--dry-run` flag that drafts and
  scores but rolls back instead of committing.
- `src/drafting/models.py`, `src/drafting/db.py` -- a narrow SQLAlchemy
  mirror of just the three tables this package touches, and engine/session
  setup. Generic `Uuid` column type (like `apps/review/app/models.py`) so
  the same models work against sqlite in tests and the real Postgres
  database in production.

## Running it

```
cd apps/drafting
pip install -e .[dev]
```

Set `POSTGRES_DATABASE_URL` and `ANTHROPIC_API_KEY` in the **repo-root**
`.env` (not this directory's `.env.example` -- see that file's comment).

```
# See a few drafts and their grades without writing anything:
python -m drafting.batch --limit 5 --dry-run

# Actually insert them for human review:
python -m drafting.batch --limit 5

# Full run (only after the pilot has been reviewed and approved):
python -m drafting.batch
```

Then review the results in `apps/review`'s plain-language queue
(`/review/plain-language`).

## Tests

```
cd apps/drafting
pytest
```

All tests run against an in-memory sqlite database and a mocked Anthropic
client -- never the live database or a real API call.
