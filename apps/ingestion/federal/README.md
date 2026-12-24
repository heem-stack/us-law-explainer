# Federal Ingestion Pipeline

Owns: ETL from official federal sources into the API's database schema.

Sources (see `docs/mvp-tech-spec.md` §2 and §7):
- Office of the Law Revision Counsel — U.S. Code, USLM XML (uscode.house.gov) — **keyless, implemented, wired into `cli.py`, tested against real fetched samples** (Title 1 and, for deep-nesting coverage, Title 18 § 1001/§ 7).
- eCFR — live Code of Federal Regulations, free keyless REST API (ecfr.gov/api/versioner/v1) — **keyless, implemented, wired into `cli.py`, tested against a real fetched sample**.
- GovInfo Bulk Data Repository — Federal Register, Statutes at Large (govinfo.gov) — the bulk XML itself turned out to be **keyless** (see `sources/govinfo/client.py`); Federal Register is **implemented, wired into `cli.py`, tested against a real fetched document**. Statutes at Large is not yet parsed — see "Left for a follow-up pass". A separate, keyed `api.govinfo.gov` search/metadata endpoint is also implemented but untested live (no key available this pass).
- Congress.gov API — bills, status (api.congress.gov) — **needs an API key**; client is implemented but untested live (confirmed: unauthenticated requests get HTTP 403). Parser is tested against a hand-built mock fixture shaped like the documented response. Not wired into `cli.py`'s pipeline — see why below.

## Status (end of this pass)

Working end to end, against real data, with `source_hash`-based change detection, across all three schema-feeding sources:

```
python -m federal_ingestion.cli                 # offline: parses tests/fixtures/ real samples (USLM + eCFR + GovInfo)
python -m federal_ingestion.cli --live           # live: fetches USC Title 1 + today's eCFR 1 CFR Part 1 + one FR daily issue
python -m federal_ingestion.cli --live --fr-date 2026-01-02
```

This parses USLM (U.S. Code), eCFR, and GovInfo Federal Register XML,
normalizes all three into the common intermediate representation
(`common/ir.py`), and writes into a SQLite database shaped exactly like the
documented Postgres schema (`jurisdiction`/`code_node`/`statute_version`,
`docs/mvp-tech-spec.md` §4; see "A note on the SQLite/Postgres gap" below for
the honest version of how close "shaped exactly like" really is). Re-running
against unchanged source text inserts nothing new; changed text closes out
the old `statute_version` row (`end_date` set) and inserts a new one, per
§7's history-preservation rule.

**56 tests pass** (`pytest`), covering parsers, clients (via mocked HTTP —
see `tests/test_clients.py`), the schema writer's change-detection rules,
and `cli.py` itself end to end.

## Gap-analysis pass (this update)

A second pass re-verified every gap from the first pass and did a systematic
hunt for incomplete/dead code, cross-checked against an independent `codex
exec` review. Real findings, and what was done about each:

**Fixed:**
- **USLM parser silently dropped most real statutory text.** `STRUCTURAL_TAGS`
  stopped at `subsection`, and only a node's direct `<content>` child was
  read. Real U.S. Code sections routinely nest `paragraph`/`subparagraph`/
  `clause`/etc. one or more levels deeper (confirmed against 18 U.S.C. § 1001,
  the "false statements" statute, and § 7) — those sections' content was
  previously extracted as *empty*. Also fixed: a node that has nested
  children can still carry its own lead-in (`<chapeau>`) and closing
  (`<continuation>`) text around them (e.g. "whoever ... knowingly and
  willfully—" before a numbered list, "...shall be fined ..." after it) —
  previously silently dropped entirely. Both are now captured, at every
  nesting level, with no duplication between a parent's own text and its
  children's. See `sources/uslm/parser.py` module docstring and
  `tests/test_uslm_parser.py`.
- **eCFR identifiers embedded the fetch date, breaking change detection
  across daily runs.** (introduced in an earlier pass of this same
  workstream.) `schema_writer` looks up a code_node by its stable
  identifier; if that identifier changes every day, re-ingesting the same
  CFR part on a different day creates a brand-new node instead of comparing
  against the existing one — silently defeating §7's entire
  history-preservation design for eCFR. Fixed: the date now only appears in
  `source_url` (where a point-in-time link is actually correct), never in
  `identifier`. Regression-tested in both the parser test and an
  integration test in `test_normalize_and_schema_writer.py` that actually
  re-ingests on a *different* date (the original idempotency test only
  repeated the same date, so it couldn't have caught this).
- **GovInfo Federal Register: document type computed then discarded, and
  `<CFR>` linkage extracted then thrown away.** `DOCUMENT_TAGS` correctly
  distinguished final rules/proposed rules/notices, but every result was
  written with the generic `node_type="federal_register_document"` anyway.
  Fixed: `node_type` is now `final_rule`/`proposed_rule`/`notice`. Separately,
  the `<CFR>` citation a document amends (e.g. "14 CFR Part 39") was computed
  into a local variable and explicitly discarded (`_ = cfr_citation`) despite
  a docstring claiming it was "captured... for future use" — it wasn't,
  anywhere. Fixed: added `IRCodeNode.amends_citation` (a general-purpose
  optional field, not GovInfo-specific) and populated it; `schema_writer`
  still doesn't persist it anywhere (the documented schema's `citation_edge`
  table is the real destination — unchanged follow-up item, now at least
  not losing the data before that wiring happens).
- **GovInfo and Congress.gov were fully built but never called from any
  production code path** — their parsers were exercised only by their own
  tests, with no caller connecting fetch → parse → normalize → write.
  Federal Register is now wired into `cli.py` (both `--live` and offline
  modes). Congress.gov is deliberately still not wired in — see below.
- **Several client-layer functions had zero test coverage** (only parsers,
  fed from hand-captured samples, were tested): `uslm.client.fetch_title_xml`/
  `title_zip_url`, `ecfr.client.fetch_titles`/`fetch_structure`,
  `govinfo.client.fetch_bulk_listing`/`fetch_bulk_file`/`fetch_package_summary`
  (including its `MissingAPIKeyError` path), and `congress.client.fetch_bill`
  (including its `MissingAPIKeyError` path). Added `tests/test_clients.py`
  (17 tests) using `httpx.MockTransport` — no live network needed.
- **`cli.py` itself had zero test coverage.** Added `tests/test_cli.py`,
  exercising the full offline pipeline and confirming idempotent re-runs.
- **Parsers failed silently (empty `IRDocument`, no error) on structurally
  wrong input**, rather than failing loudly — e.g. a malformed eCFR response
  with an unrecognized root `TYPE` would just produce zero nodes with no
  indication anything was wrong. Added minimal defensive checks (not full
  XSD schema validation — see "Not fixed" below) to `uslm.parser.parse_uslm`
  (already had one; now tested), `ecfr.parser.parse_ecfr_part`, and
  `govinfo.parser.parse_federal_register_day`, each raising a clear
  `ValueError` naming what was expected vs. what was found.

**Not fixed (scoped as genuine follow-up work, with specifics below):**
- **Full XSD schema validation before persistence** (spec §7's "validated
  against each source's own published schema"). The new defensive checks
  above catch gross structural mismatches cheaply, but a real XSD
  validation stage (OLRC publishes USLM's schema; eCFR's DIVn format and
  GovInfo's FR format don't appear to have a published XSD, only informal
  documentation) is a larger, separate piece of work.
- **Statutes at Large.** See its own section below — this pass went further
  than before (confirmed the format via a real partial fetch) but still
  stops short of a parser.
- **Live Postgres wiring**, **orchestration (Airflow/Dagster)**,
  **per-section USLM effective dates**, and **CourtListener/Free Law
  Project** remain as described further down — re-verified accurate, no
  change from the previous pass.

## Congress.gov: why it's still not wired into `cli.py`

Not an oversight: `parse_bill()` produces a `BillContext` (congress, bill
type/number, title, latest action, sponsors) — legislative *process* data,
explicitly separate from codified statute text per `docs/mvp-tech-spec.md`
§2 ("this is bill-tracking, not codified statute text"). The documented
schema (§4) has no table for it. Wiring `fetch_bill`/`parse_bill` into
`cli.py` would mean inventing a destination that isn't in the spec, which
risks diverging further from the documented schema contract (see the
SQLite/Postgres note below for why that's already a live concern). The
client and parser are complete and tested against a mock (no live key this
pass); connecting them to a real destination is a follow-up for whoever owns
extending §4's schema to cover bill context, if that's wanted.

## A note on the SQLite/Postgres gap

The previous version of this README called `schema_writer`'s SQLite store "a
drop-in replacement" for Postgres. That overstated it: `schema_writer.py`
uses SQLite's `sqlite3` module directly (`?` placeholders, SQLite's own
`CREATE TABLE IF NOT EXISTS` dialect), not an ORM or query layer that could
point at either database unchanged. It also relies on a
`code_node.source_identifier` column (plus a `UNIQUE (jurisdiction_id,
source_identifier)` constraint) that doesn't exist in the documented
Postgres schema (§4) — it's how this pass's writer recognizes "have I seen
this node before" without a live database to check against. Swapping to
Postgres will need: (a) a real writer using `psycopg`/SQLAlchemy against
`apps/api`'s actual schema, and (b) a decision on how to do identifier-based
node lookups there — either add an equivalent column/index to the documented
schema, or derive a different natural key (e.g. `citation` + `jurisdiction_id`)
that the live schema already supports. The *shape* (which tables, which
columns, the versioning rule) is still faithful to §4; the storage-engine
swap is real work, not a config change.

## Statutes at Large: confirmed format, no parser yet

Previously undetermined without downloading the full ~26 MB volume file.
This pass confirmed, via an HTTP Range request (`curl -r 0-100000 ...` and
`-r 500000-700000 ...` against `STATUTE-138.xml` — no need to download the
whole file):
- Root element is `<statutesAtLarge>` under `xmlns="http://schemas.gpo.gov/xml/uslm"`
  (GPO's own USLM 2.0 variant — schema at
  `https://www.govinfo.gov/schemas/xml/uslm/uslm-2.0.17.xsd` — a different
  namespace/version from OLRC's House USLM 1.0 that `sources/uslm/parser.py`
  targets, but not a different family: it reuses the same element
  vocabulary at the law-text level — `section`, `subsection`, `paragraph`,
  `subparagraph`, `chapeau`, `content`, `clause`, `num`, `heading` all appear).
  This means the `STRUCTURAL_TAGS`/`_own_text` logic just fixed in
  `sources/uslm/parser.py` this pass is very likely adaptable, not something
  to build from scratch.
- Top-level structure differs from a single U.S. Code title, though:
  `<collection role="statutesParts"><component role="statutesPart">` wraps
  front matter (`preface`, `toc`, `listOfPublicLaws`) before reaching actual
  enacted law text — a parser would need a different entry point than
  USLM's `<main><title>`.
- Range requests work cleanly against the Bulk Data Repository (`206
  Partial Content`), so "the file is too big" is no longer a real blocker
  for *building* a parser/fixture — just something the next pass should
  budget time for doing carefully (confirming where one `<law>`'s boundary
  actually is, trimming a real one-law fixture, handling the different
  top-level entry point) rather than rushing untested.

## Project layout

```
src/federal_ingestion/
  common/
    ir.py             # shared intermediate representation (IRCodeNode, IRStatuteVersion, IRDocument)
    hashing.py         # source_hash (sha256 of raw_text) for change detection
    schema_writer.py   # writes IR into the documented schema shape (SQLite now, swap for Postgres later -- see note above)
  sources/
    uslm/              # U.S. Code (OLRC USLM XML)
    ecfr/              # Code of Federal Regulations (eCFR Versioner API)
    govinfo/           # Federal Register / Statutes at Large (GovInfo Bulk Data Repository)
    congress/          # Bill/legislative-status context (Congress.gov API) -- not wired into cli.py, see above
  normalize.py          # merges per-source IRDocuments before writing
  cli.py                # end-to-end demo entrypoint (offline or --live); wires USLM + eCFR + GovInfo FR
tests/
  fixtures/             # REAL samples fetched/trimmed during this workstream (see provenance notes in each test file)
  test_*.py
```

## What needs an API key to go further

- `CONGRESS_GOV_API_KEY` (`.env.example`) — get one free at https://api.congress.gov/sign-up/. Needed for any live Congress.gov call; `sources/congress/client.py` raises a clear `MissingAPIKeyError` without it.
- `GOVINFO_API_KEY` (`.env.example`) — get one free at https://api.data.gov/signup/. **Not** needed for the Bulk Data Repository itself (what `sources/govinfo/client.py` actually uses for ingestion); only needed for `fetch_package_summary`, the keyed `api.govinfo.gov` metadata-search endpoint, which is implemented but untested live this pass.

## Left for a follow-up pass

- **Wire `schema_writer` to live Postgres** — see "A note on the SQLite/Postgres gap" above for what this actually involves (not a drop-in swap).
- **Statutes at Large parser** — see its own section above; format is now confirmed, parser is not yet built.
- **Citation graph wiring**: `IRCodeNode.amends_citation` now carries the Federal Register's `<CFR>` linkage through the IR, but `schema_writer` doesn't yet write it to `citation_edge` — `apps/api`'s schema has the table; connecting the two is a small follow-up now that the data isn't being thrown away.
- **Full XSD/published-schema validation** before persistence (see "Not fixed" above) — current defensive checks catch gross structural mismatches, not full conformance.
- **USLM per-section effective dates**: currently every section in one title's XML gets the same `effective_date` (the release point's `dcterms:created` timestamp), since USLM doesn't stamp per-section effective dates. A more precise date would require cross-referencing each section's amending Public Law — out of scope for this pass.
- **Orchestration** (Airflow/Dagster scheduling per §7) is not set up; `cli.py` is a manual/demo entrypoint only — it also still hard-codes which title/part/day to fetch rather than discovering and iterating the full federal corpus.
- **CourtListener/Free Law Project** (case-law verification, §2's source table) was never in this workstream's assigned source list (USLM, eCFR, GovInfo, Congress.gov only) and isn't implemented here — likely belongs to whichever workstream owns the legal-status verification pipeline (§6).
- **Repeal/disappearance detection**: all three statute-producing parsers always emit `status="active"`; `schema_writer` only reacts to a changed `source_hash`, so a provision that's repealed and disappears from a later source fetch is never marked repealed — it just stays "current" forever with stale text. Detecting "this used to exist in this source's scope and no longer does" and closing it out as repealed is a real, moderately-scoped follow-up (needs a notion of a run's "scope" — e.g. all nodes under one title/part — to know what *should* have reappeared).
- **Congress.gov and GovInfo's keyed search API**: implemented, but untested against a live response — get the API keys above and re-run the live paths to confirm before relying on them in production.

## Environment

Copy `.env.example` (repo root) to `.env` and fill in whichever keys you have; see above for which calls need which key.
