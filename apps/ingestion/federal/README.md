# Federal Ingestion Pipeline

Owns: ETL from official federal sources into the API's database schema.

Sources (see `docs/mvp-tech-spec.md` §2 and §7):
- Office of the Law Revision Counsel — U.S. Code, USLM XML (uscode.house.gov) — **keyless, implemented, tested against a real fetched sample**
- eCFR — live Code of Federal Regulations, free keyless REST API (ecfr.gov/api/versioner/v1) — **keyless, implemented, tested against a real fetched sample**
- GovInfo Bulk Data Repository — Federal Register, Statutes at Large (govinfo.gov) — **the bulk XML itself turned out to be keyless** (see `sources/govinfo/client.py`); implemented and tested against a real fetched Federal Register document. A separate, keyed `api.govinfo.gov` search/metadata endpoint is also wired up but untested live (no key available this pass).
- Congress.gov API — bills, status (api.congress.gov) — **needs an API key**; client is implemented but untested live (confirmed: unauthenticated requests get HTTP 403). Parser is tested against a hand-built mock fixture shaped like the documented response.

## Status (end of this pass)

Working end to end, against real data, with `source_hash`-based change detection:

```
python -m federal_ingestion.cli            # offline: parses tests/fixtures/ real samples
python -m federal_ingestion.cli --live      # live: fetches USC Title 1 + today's eCFR 1 CFR Part 1
```

This parses USLM (U.S. Code) + eCFR XML, normalizes both into the common
intermediate representation (`common/ir.py`), and writes into a SQLite
database shaped exactly like the documented Postgres schema
(`jurisdiction`/`code_node`/`statute_version`, `docs/mvp-tech-spec.md` §4) —
so the ETL logic is already fully testable and swaps over to the live
Postgres connection without parser changes once it's up. Re-running against
unchanged source text inserts nothing new; changed text closes out the old
`statute_version` row (`end_date` set) and inserts a new one, per §7's
history-preservation rule.

All four parsers have unit tests (29 total, `pytest`) run against **real
samples fetched during this workstream** (not hand-written fixtures) for
USLM, eCFR, and GovInfo; Congress.gov is tested against a clearly labeled
mock (see `tests/fixtures/`).

## Project layout

```
src/federal_ingestion/
  common/
    ir.py             # shared intermediate representation (IRCodeNode, IRStatuteVersion, IRDocument)
    hashing.py         # source_hash (sha256 of raw_text) for change detection
    schema_writer.py   # writes IR into the documented schema shape (SQLite now, swap for Postgres later)
  sources/
    uslm/              # U.S. Code (OLRC USLM XML)
    ecfr/              # Code of Federal Regulations (eCFR Versioner API)
    govinfo/           # Federal Register / Statutes at Large (GovInfo Bulk Data Repository)
    congress/          # Bill/legislative-status context (Congress.gov API)
  normalize.py          # merges per-source IRDocuments before writing
  cli.py                # end-to-end demo entrypoint (offline or --live)
tests/
  fixtures/             # REAL samples fetched/trimmed during this workstream (see provenance notes in each test file)
  test_*.py
```

## What needs an API key to go further

- `CONGRESS_GOV_API_KEY` (`.env.example`) — get one free at https://api.congress.gov/sign-up/. Needed for any live Congress.gov call; `sources/congress/client.py` raises a clear `MissingAPIKeyError` without it.
- `GOVINFO_API_KEY` (`.env.example`) — get one free at https://api.data.gov/signup/. **Not** needed for the Bulk Data Repository itself (what `sources/govinfo/client.py` actually uses for ingestion); only needed for `fetch_package_summary`, the keyed `api.govinfo.gov` metadata-search endpoint, which is implemented but untested live this pass.

## Left for a follow-up pass

- **Wire `schema_writer` to live Postgres** once `apps/api`'s schema is migrated up — it's a drop-in replacement for `common/schema_writer.py`'s SQLite connection; no parser changes needed. (This pass wrote JSON/SQLite-shaped output per the brief, since the live DB wasn't confirmed up yet.)
- **Statutes at Large**: the bulk JSON listing and URL pattern are implemented (`statutes_at_large_volume_url`), but no sample was fetched/parsed — the smallest available volume file is ~26 MB, too large for a quick real-sample pass. A parser for its XML (structurally similar to the Federal Register's legacy DIVn-style markup, not yet confirmed) is a follow-up item.
- **Citation graph wiring**: the Federal Register parser already extracts each document's `<CFR>` citation (e.g. "14 CFR Part 39") it amends, but doesn't yet write a `citation_edge` row — `apps/api`'s schema has the table; connecting the two is a small follow-up.
- **USLM per-section effective dates**: currently every section in one title's XML gets the same `effective_date` (the release point's `dcterms:created` timestamp), since USLM doesn't stamp per-section effective dates. A more precise date would require cross-referencing each section's amending Public Law — out of scope for this pass.
- **Orchestration** (Airflow/Dagster scheduling per §7) is not set up; `cli.py` is a manual/demo entrypoint only.
- **Congress.gov and GovInfo's keyed search API**: implemented, but untested against a live response — get the API keys above and re-run the live paths to confirm before relying on them in production.

## Environment

Copy `.env.example` (repo root) to `.env` and fill in whichever keys you have; see above for which calls need which key.
