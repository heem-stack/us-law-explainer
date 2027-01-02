# apps/review -- editorial review tool

Internal admin tool for the US Law Explainer. **Not the public-facing product.**
This is the legal-risk control plane described in `docs/mvp-tech-spec.md` §6: the
only place in the system allowed to flip `plain_language_summary.human_reviewed`
to `true` or `case_statute_impact.verification_status` to `'human_verified'`.

See `docs/mvp-tech-spec.md` §6/§11 and `docs/research-report.md` for the full
product context. `app/models.py` mirrors the live schema owned by
`apps/api/app/models/*` -- see that directory for the actual DDL/migrations.

## Login

Every page except `/healthz` needs an HTTP Basic login (`app/auth.py`). Set
`REVIEW_USERS=name:password,name2:password2`; the logged-in name is what gets
recorded as `reviewed_by` / `added_by`. With a non-sqlite `DATABASE_URL` and no
`REVIEW_USERS` the app refuses to start. A local sqlite file with none set runs
without a login, as `local-reviewer`. Requests a browser marks as coming from
another website are refused.

Against a shared database each password must have at least 16 characters, and an
address that gets the login wrong 10 times has to wait 15 minutes. Passwords are
sent with each request, so serve the app only over HTTPS. A proxy in front of it
must pass the original `Host` header through, or form posts will be refused, and
should set `X-Real-IP`, or every visitor counts as one address.

## Four areas

1. **Plain-language review** (`/review/plain-language`) -- shows the original
   statute text next to the summary and a **from-scratch Flesch-Kincaid
   grade-level score** (`app/services/flesch_kincaid.py`), and lets an editor
   edit/approve/reject. Only "approve" sets `human_reviewed = true`. There is no
   status column, so a rejected summary is one with `human_reviewed = false` and
   `reviewed_at` set; it leaves the queue and is listed under "Rejected", where
   saving it sends it back for review. Editing an approved summary takes it off
   the public site until it is approved again.

2. **Laws without a summary** (`/review/missing-summaries`) -- laws in force with
   no summary approved or waiting, searchable by the start of a citation or by
   words in the heading. An editor writes the summary by hand or, when a model
   server is set up (see "Drafting with a free model"), presses "Draft with AI"
   (`app/services/llm_drafting.py`; statute text only, no outside knowledge).
   Both go to the review queue with `human_reviewed = false`.

3. **Legal-status verification** (`/review/legal-status`) -- lists
   `case_statute_impact` rows with `verification_status = 'ai_candidate'`, calls
   the Free Law Project's CourtListener citation-lookup API
   (`app/services/courtlistener.py`) to confirm the cited case exists, and shows
   the editor a link to the actual opinion so they can separately judge whether
   the case supports the claimed `impact_type` -- that second judgment is never
   automated. A human "verify" action is refused (HTTP 422) unless the citation
   existence check passes in that same request; only that action sets
   `verification_status = 'human_verified'`. "Add a court case" enters a case by
   hand; it starts as `'ai_candidate'`, the schema's only unverified status, and
   goes through the same check. Case links are never drafted by a model.

4. **Curated disparity loader** (`/review/disparity`) -- a form and a bulk
   YAML/JSON file-upload form (both reachable from `/review/disparity`) for
   editorial staff to add `demographic_impact_annotation` rows by hand.
   `source_name`, `source_url`, `source_year`, and `population_studied` are
   enforced as required at the Pydantic validation layer
   (`app/schemas.py::DemographicAnnotationCreate`), not merely nullable
   columns. **No AI-generated disparity claim is ever accepted here** -- there is
   no code path in this app that writes to this table except a human-submitted
   form or a human-reviewed import file. Entries can be edited and deleted.
   Give a `citation` to link an entry to its law; the public site only shows
   linked entries, and the list flags the rest.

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

## Hosting it

The `Dockerfile` here runs the tool on any container host. On Railway, beside the API:

1. In Neon's SQL editor, make a database login for this tool. It can read the laws and
   change only what an editor reviews. Put a long password of your own in the first line.

   ```sql
   CREATE ROLE law_review LOGIN PASSWORD 'put-a-long-password-here';
   GRANT USAGE ON SCHEMA public TO law_review;
   GRANT SELECT ON jurisdiction, code_node, statute_version TO law_review;
   GRANT SELECT, INSERT, UPDATE, DELETE
     ON plain_language_summary, case_statute_impact, demographic_impact_annotation TO law_review;
   ```

2. In the Railway project that runs the API, add a service from this repository. In its
   settings set Root Directory to `/apps/review`, Watch Paths to `/apps/review/**`, the
   healthcheck path to `/healthz`, and turn Serverless on, so it sleeps when nobody uses it.
3. Add its variables: `DATABASE_URL` (Neon's address with the login from step 1),
   `REVIEW_USERS`, and `COURTLISTENER_API_KEY` (a free token from a courtlistener.com
   account; without it no court ruling can be confirmed).
4. Under Networking, generate a domain. The first page after a sleep can take some
   seconds, or need one reload.

It must not run migrations, and it does not: only the API does.

## Drafting with a free model

"Draft with AI" uses an open model that runs on a computer of ours, so it costs
nothing per summary and no paid service is involved. It needs about 14 GB of free
memory and no graphics card. With [llama.cpp](https://github.com/ggml-org/llama.cpp):

```bash
llama-server -hf unsloth/gemma-4-26B-A4B-it-GGUF:UD-Q3_K_M --no-mmproj \
  -c 16384 -np 2 --swa-full --port 8080 --chat-template-kwargs '{"enable_thinking":false}'
```

then in `.env`:

```
DRAFT_MODEL_URL=http://localhost:8080/v1
DRAFT_MODEL=gemma-4-26B-A4B-it-UD-Q3_K_M
```

The first start downloads the model (12.7 GB, Apache-2.0). `-np 2` with `-c 16384`
gives the writer and the checker 8,192 tokens each, so the server does not read the
law again for every request. With a smaller context some servers drop the start of a
law without saying so; the tool compares how much the server says it read with what
was sent, and refuses the draft if part was dropped. Ollama and LM Studio speak the
same format, but the scores below are for this model file.

A draft is made one part of the law at a time: rewrite, check, correct. The steps are
at the top of `app/services/llm_drafting.py`. The everyday wording and the meanings
under "Words to know" come from the lists in `app/services/legal_words.py`, which an
editor can add to. A part that does not pass the checks is shown "In the law's own
words", so a doubtful rewrite is never presented as if it were right.

Accuracy, on two sets of 100 laws that were not used to build the method, each read against
the law by one reader (Claude, not a lawyer):

| Result | First 100 | Second 100 |
|---|---|---|
| Accurate, nothing to change | 71 | 61 |
| Accurate, wording or layout could be better | 21 | 27 |
| Wrong or misleading | 4 | 10 |
| Nothing saved, write the summary by hand | 4 | 2 |
| **Accurate in all** | **92** | **88** |

The goal was 97 of 100, and both sets miss it. With 100 laws the true rate could be anywhere
from about 85% to 96% for the first set and 80% to 93% for the second, so the two do not show
a change. What was wrong:

- a condition was told as a fact, or a rule about some people as a rule about all of them;
- "fails to do A and B" was told as failing at both;
- a duty was given to the wrong party;
- a list lost its opening words, so an item read as an order;
- "except as otherwise provided", or part of a warning, was left out;
- a word was explained in a sense it does not have in that law, such as "estate" in land.

The rules, word lists and prompts were changed after each set. The 12 laws that failed in the
second set, and 13 that had not, were then drafted again: 23 of the 25 came out accurate, and the last two did
after one more fix each. Those laws were used to make the changes, so that is a check of the
fixes, not a new score. Expect about one draft in ten to be
wrong, and compare every draft with its law.

The middle reading grade in the first set was 11.3, against 18.1 for the laws. The longest law
was about 3,400 characters; longer ones are not tested. A draft took 3 to 4 minutes on average,
and up to 14, on a 4-core computer. The test ran the model file inside Python, not through the
server command above.

The review page also compares the numbers in a summary with those in the law
(`app/services/summary_check.py`) and lists any that do not match.

## Tests

```bash
python -m pytest tests/ -v
```

`tests/test_gates.py` is the most important file in this app: it asserts, against
a real FastAPI app and a real (sqlite) database, that there is no code path other
than the explicit human-review action that can set `human_reviewed = true` or
`verification_status = 'human_verified'` -- including that a "save edit" or
"reject" action never sets either flag, and that "verify" is refused whenever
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

`app/services/llm_tracing.py` wraps the drafting call with LangSmith's
`@traceable` decorator so drafts can be traced and debugged. Tracing is strictly
opt-in (`LANGSMITH_TRACING=true` in `.env`): if langsmith isn't installed or
configured, drafting runs exactly as if undecorated. It is never load-bearing
for the safety gate -- that gate is the `human_reviewed` / `verification_status`
columns, enforced in `app/routers/*.py` and (per `mvp-tech-spec.md` §8)
independently again at the public API layer.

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

`code_node.citation` has no index, so searching "Laws without a summary" and
looking a law up by citation scan the whole table. At 1.8 million rows that
measured about half a second on a development Postgres. Expression indexes on `lower(citation)` (plain, and
with `text_pattern_ops` for the prefix search) belong in an `apps/api` migration.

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
