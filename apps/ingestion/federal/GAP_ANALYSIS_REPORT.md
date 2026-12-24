# Gap Analysis + Remediation Report — apps/ingestion/federal

Requested by the US law rights research tool (coordinating session) as part
of a project-wide QA pass. Scope: full read of every file in
`apps/ingestion/federal/`, gap analysis against `docs/mvp-tech-spec.md` §2
and §7, a systematic hunt for incomplete/dead code, cross-checked against an
independent `codex exec` review, with real findings fixed directly in code
where reasonable and everything else documented precisely.

Before/after: 29 tests → **56 tests**, all passing.

## Method

1. Read every source and test file in full (not a skim).
2. Fetched additional real samples beyond what the first pass had captured
   — specifically 18 U.S.C. § 1001 and § 7 (deep subsection/paragraph
   nesting, confirmed via a real OLRC download) and a partial Statutes at
   Large fetch (confirmed format via HTTP Range requests, no full 26 MB
   download needed) — to verify claims against real data rather than only
   the narrow fixtures already in the repo.
3. Ran an independent `codex exec` review (`codex-cli 0.154.0`, read-only
   sandbox) against the same code, with the same brief (incomplete
   features, dead code, spec gaps), for inter-rater reliability.
4. Where my findings and codex's findings agreed, treated that as higher
   confidence. Codex surfaced several real issues I hadn't caught yet at
   that point (notably the eCFR identifier-stability bug, below) — both
   directions of cross-checking caught real things.
5. Fixed every finding reasonably fixable in this pass directly in code,
   re-ran the full test suite after each fix, and added regression tests
   for each bug (not just happy-path tests for new code).
6. Documented, precisely, everything left (see `README.md`'s "Left for a
   follow-up pass" — not duplicated in full here).

## Findings and resolutions

### 1. [HIGH, fixed] USLM parser silently dropped most real statutory text

**Found by:** both (independently — I found it probing Title 18 for deep
nesting before seeing codex's output; codex found it via the same Title 18
sample, which I'd left in `scratch_samples/` at the time of its review).

`STRUCTURAL_TAGS` in `sources/uslm/parser.py` stopped at `subsection`, and
text extraction read only a node's direct `<content>` child. Real U.S. Code
sections very commonly nest further: 18 U.S.C. § 1001 (the "false
statements" statute — about as core a provision as exists) has
`subsection > paragraph`, each paragraph carrying its own `<content>`, and
the subsection itself carrying only a `<chapeau>` (lead-in: "Except as
otherwise provided ... whoever ... knowingly and willfully—") and
`<continuation>` (closing: "...shall be fined ... or both."), no direct
`<content>` at all. With the pre-fix parser, subsection (a) of § 1001 — the
actual core of the statute — would have produced **zero** statute_version
text. § 7 (jurisdiction definitions) has the identical shape one level
shallower (`section > paragraph` directly, no subsection).

**Fix:** extended `STRUCTURAL_TAGS` through the full USLM nesting hierarchy
(`paragraph`, `subparagraph`, `clause`, `subclause`, `item`, `subitem`), and
replaced the content-only extraction with `_own_text()`, which gathers a
node's `<chapeau>`, `<content>`, and `<continuation>` direct children (in
document order) — the node's own text, excluding its nested children's own
text, so nothing is duplicated and nothing is lost regardless of which
level actually carries the words. Citation-building was generalized the
same way (`PARENTHETICAL_LEVELS`): any level from `subsection` down now
correctly produces `18 U.S.C. § 1001(a)(1)` rather than a wrong
`18 U.S.C. paragraph 1`.

**Verified:** manually confirmed against a real, live-fetched 18 U.S.C.
§ 1001 extract (not just the existing narrow Title 1 fixture) that every
paragraph, chapeau, and continuation is now captured with no duplication.
New tests in `test_uslm_parser.py`.

### 2. [HIGH, fixed] eCFR identifiers embedded the fetch date, breaking change detection across daily runs

**Found by:** codex (I had not caught this one before its review landed).

`parse_ecfr_part` replaced a `_SUBSTITUTE_DATE_` placeholder in
`hierarchy_metadata`'s `path` with the actual `as_of` date, and used the
result as `code_node.identifier`. `schema_writer` looks up an existing
code_node by that identifier to decide "have I seen this before" and
compares `source_hash` only within whatever node it resolves to. Since the
identifier changed every day, re-ingesting the *same* CFR part on a
*different* day would create a brand-new, unrelated code_node instead of
reusing the existing one and comparing hashes — silently defeating §7's
entire history-preservation design for eCFR specifically (USLM and GovInfo
were unaffected; this was eCFR-only). The existing idempotency test in
`test_normalize_and_schema_writer.py` used the *same* date for both runs, so
it couldn't have caught this.

**Fix:** the date is now stripped entirely from `identifier` (kept only in
`source_url`, where a point-in-time link is actually the correct behavior).

**Verified:** new regression test that explicitly re-ingests the same real
fixture with two *different* `as_of` dates and confirms `schema_writer`
reuses the same code_node (`nodes_written == 0`, `versions_unchanged == 1`)
rather than creating a duplicate. Also unit-tested at the parser level
(`test_identifier_is_stable_across_different_as_of_dates`).

### 3. [MEDIUM, fixed] GovInfo: document type computed then discarded; `<CFR>` linkage extracted then thrown away

**Found by:** codex, independently confirmed.

`DOCUMENT_TAGS` correctly distinguished `RULE`/`PRORULE`/`NOTICE` into
`final_rule`/`proposed_rule`/`notice`, but the loop ignored that value and
always wrote `node_type="federal_register_document"`. Separately,
`cfr_citation` (the `<CFR>` element, e.g. "14 CFR Part 39" — which CFR part
this document amends) was computed and then explicitly discarded
(`_ = cfr_citation`), despite a docstring claiming it was "captured... for
future use" — it wasn't captured anywhere.

**Fix:** `node_type` now uses the actual document type. Added a new
general-purpose `IRCodeNode.amends_citation` field (not GovInfo-specific —
any source can use it for a similar "this amends X" relationship) and
populated it from `cfr_citation`. `schema_writer` still doesn't persist this
field anywhere yet — `citation_edge` is the documented destination and that
wiring is unchanged as a follow-up — but the data is no longer thrown away
before that wiring can happen.

**Verified:** updated `test_govinfo_parser.py` to assert the specific
document type and the new `amends_citation` value against the real fixture.

### 4. [MEDIUM, fixed] GovInfo and Congress.gov built but never called from any production code path

**Found by:** both.

`cli.py`'s `run()` only ever called USLM and eCFR; GovInfo's and
Congress.gov's clients/parsers were fully built and individually tested but
had no caller connecting fetch → parse → normalize → write — pure
integration gaps, not bugs in the units themselves.

**Fix:** GovInfo (Federal Register) is now wired into `cli.py`, both
`--live` (fetches a real daily issue via the keyless Bulk Data Repository,
date selectable with `--fr-date`) and offline (parses the existing real
fixture) modes. Congress.gov is deliberately **not** wired in — see
README's "Congress.gov: why it's still not wired into cli.py" for why
(no destination table for `BillContext` exists in the documented schema;
inventing one here risks diverging further from the schema contract).

**Verified:** new `test_cli.py` confirms all three sources now land in the
SQLite output of one `cli.run()` call, and that re-running is idempotent.

### 5. [MEDIUM, fixed] Zero test coverage for most client-layer (HTTP-fetching) code

**Found by:** me (confirmed independently by codex's unused-function
inventory, which lists several of the same functions as having no call
sites at all, let alone test coverage).

Only parsers (fed from hand-captured real samples) had tests. `uslm.client`,
`ecfr.client`, `govinfo.client`, and `congress.client` — the actual network
code — had none: no test ever exercised `fetch_title_xml`,
`_extract_single_xml_member`, `fetch_titles`, `fetch_structure`,
`fetch_bulk_listing`, `fetch_bulk_file`, `fetch_package_summary` (or its
`MissingAPIKeyError` path), or `fetch_bill` (or its own
`MissingAPIKeyError` path).

**Fix:** added `tests/test_clients.py` (17 tests), using
`httpx.MockTransport` to exercise request construction, response handling,
and error paths without live network access.

### 6. [MEDIUM, fixed] `cli.py` itself had zero test coverage

**Found by:** me.

The only prior evidence `cli.py` worked was manual `python -m
federal_ingestion.cli` runs during development — never asserted by the test
suite.

**Fix:** added `tests/test_cli.py` — full offline pipeline run, asserting
all three wired sources land in the database, plus an idempotent-rerun
check.

### 7. [MEDIUM, fixed] Parsers failed silently on structurally wrong input

**Found by:** codex (framed as "no XSD validation"); I scoped a smaller,
immediately actionable version of the same concern.

`etree.fromstring()` followed directly by extraction meant a well-formed
but structurally wrong document (e.g. an eCFR response whose root `TYPE`
isn't recognized) would silently produce an **empty** `IRDocument` — no
error, easy to mistake for "this part genuinely has no text" rather than
"something is wrong with what was fetched."

**Fix:** added defensive checks (not full XSD validation — see below) to
`parse_ecfr_part` and `parse_federal_register_day` that raise a clear
`ValueError` naming what was expected vs. found; `parse_uslm` already had
an equivalent check (missing `<main>`) but it was untested — now covered.
Full published-schema validation (USLM has one; eCFR's DIVn format and
GovInfo's FR format don't appear to have a published XSD, only informal
documentation) remains a larger, separate follow-up — documented as such
rather than attempted as a quick fix.

**Verified:** new tests for each parser confirming the `ValueError` on
malformed root elements.

### 8. [MEDIUM, documented not fixed] Statutes at Large: format now confirmed, no parser yet

**Found by:** both (codex flagged the absent parser; I'd already flagged it
in the previous pass's README as a follow-up item — this pass went further
by actually confirming the format via a real partial fetch instead of
leaving it as an open question).

The spec (§2) explicitly includes Statutes at Large as a GovInfo source. A
full volume file is ~26 MB — too large to download and parse carefully
within this pass's scope, which is why the previous pass left it entirely
unconfirmed. This pass used HTTP Range requests (`curl -r 0-100000`, `curl
-r 500000-700000` against the real `STATUTE-138.xml`, no full download)
and confirmed: it's GPO's own USLM 2.0 variant, with substantial element
overlap with the House USLM 1.0 format this pass's `sources/uslm/parser.py`
already handles (`section`, `subsection`, `paragraph`, `chapeau`, `content`,
etc. all appear), but a different top-level entry point
(`<collection><component>` wrapping front matter before reaching actual law
text, vs. USLM's `<main><title>`). Precise findings are in `README.md`'s
dedicated section. Not implemented this pass — the format is now confirmed
enough that the next pass can build and test a parser directly rather than
spending its first effort re-deriving what this pass already found, but
actually doing that carefully (trimming a real fixture, confirming law
boundaries, handling the different entry point) is real, separate work I
didn't think should be rushed under this pass's remaining budget.

### 9. [MEDIUM, documented not fixed] SQLite→Postgres "drop-in replacement" claim was overstated

**Found by:** codex.

The previous README described `schema_writer`'s SQLite store as "a
drop-in replacement" for a live Postgres connection. Codex correctly
pointed out this understates the gap: the writer uses `sqlite3` directly
(SQLite placeholder syntax, SQLite's own DDL dialect) and depends on a
`code_node.source_identifier` column plus a uniqueness constraint that
doesn't exist in the documented Postgres schema — needed in this pass's
writer purely to answer "have I seen this node before" without a live
database to check against.

**Fix:** corrected the README claim with a precise explanation of what
swapping to Postgres will actually require (a real `psycopg`/SQLAlchemy
writer, and a decision on how to do identifier-based lookups against the
schema as actually documented). No code change — this was a
documentation-accuracy fix, since actually building the Postgres writer
remains correctly scoped as a follow-up (no live DB was available to build
or test against this pass either).

### 10. [LOW, documented not fixed] Repeal/disappearance detection is absent

**Found by:** codex.

All three statute-producing parsers always emit `status="active"`;
`schema_writer`'s change detection only reacts to a changed `source_hash` —
a provision that's repealed and disappears from a later source fetch is
never marked repealed, and just stays "current" indefinitely with stale
text. This is a real, legitimate gap, but a complete fix needs a new
concept this codebase doesn't have yet (a run's "scope," e.g. "every node
under this title/part," to know what *should* have reappeared and flag
what didn't) — genuinely more design work than a quick fix, so it's
documented in the README's follow-up list with the specific missing
building block named, rather than attempted partially.

### 11. [scope clarification, not a defect] CourtListener/Free Law Project absent

**Found by:** codex (flagged as a spec-table gap); I confirmed this was a
deliberate scope boundary, not an oversight — it was never in this
workstream's assigned source list (the original task brief named exactly
USLM, eCFR, GovInfo, Congress.gov).

**Resolution:** documented explicitly in the README as a scope boundary
likely belonging to whichever workstream owns the legal-status verification
pipeline (spec §6), rather than left as an apparently-forgotten gap.

## What I did not change

- Did not touch `apps/api`, `apps/web`, or `apps/ingestion/state` — outside
  this workstream's ownership per the original task brief.
- Did not attempt the Statutes at Large parser, live Postgres wiring, or
  repeal-detection — each requires either a large real-data investigation
  (done, for Statutes at Large) or new design work (scope/repeal-detection)
  that risks shipping something half-tested under this pass's remaining
  budget. Each is documented precisely enough that a follow-up pass can
  start from confirmed facts rather than open questions.
- Did not add orchestration (Airflow/Dagster) — unchanged from the original
  pass's scope decision; `cli.py` remains a manual/demo entrypoint.
