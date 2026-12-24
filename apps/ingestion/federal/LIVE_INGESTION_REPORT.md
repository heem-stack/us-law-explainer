# Live Production Ingestion Report

Requested by the US law rights research tool (coordinating session) to
wire `apps/ingestion/federal` to the real, deployed Postgres database
(Neon) that `apps/api` serves `usalawexplained.com` /
`us-law-explainer-production.up.railway.app` from, and to prove it out with
a real ingestion run. This writeup covers what was ingested, how the schema
drift the coordinating session flagged was verified and handled, and how
the result was confirmed via the live API.

## What was ingested

- **U.S. Code, full Title 1** ("General Provisions") — fetched live from
  `uscode.house.gov` at release point Public Law 119-162 (not including
  119-155). All chapters, sections, and subsections (including the deep
  `section > subsection > paragraph`-style nesting this pass's earlier gap
  analysis fixed, e.g. 1 U.S.C. § 7's three subsections).
- **1 CFR Part 1** ("Definitions") — fetched live from the eCFR Versioner
  API, as of 2026-12-22 (the most recent date the API had a snapshot for;
  literal "today" returned 404 — eCFR hadn't published a snapshot for that
  date yet at the time of this run).
- GovInfo (Federal Register) was **not** included in this production
  write — the task asked specifically for "USLM + eCFR," so I scoped the
  write narrowly to that rather than also writing an unrelated FAA rule
  into production on the same pass. GovInfo wiring exists in `cli.py`
  (`--sources uslm,ecfr,govinfo`) for a future, separately-reviewed run.

## Write counts (final, live run)

```
{'nodes_written': 117, 'nodes_total': 135, 'versions_inserted': 105, 'versions_unchanged': 13}
```

- 135 `code_node` rows considered; 117 newly inserted, 18 already existed
  (see "A note on how this ran in two steps" below for why 18, not 0).
- 118 `statute_version` candidates; 105 newly inserted, 13 recognized as
  unchanged (same `source_hash` as an already-current row) and correctly
  skipped rather than duplicated.

## Schema drift: verified, not assumed

Before writing anything, I read the live schema directly (not from
`apps/api`'s model files, which aren't in this branch's checkout — from
`information_schema` and `pg_constraint` against the real database):

- `code_node` has no `source_identifier` column and no unique constraint
  on it, confirming the coordinating session's flag. Columns present:
  `id, jurisdiction_id, node_type, parent_id, citation, heading,
  sort_order, source_url` (plus `citation`/`id`/`jurisdiction_id`/
  `node_type` not-null constraints and the two expected foreign keys).
- `statute_version` matches the documented schema exactly, including
  `search_tsv` and `embedding` (pgvector) columns this pipeline doesn't
  populate (both nullable — left `NULL`, same as the existing seeded rows).
- **Verified, not just assumed, that `(jurisdiction_id, citation)` holds as
  a natural key in practice**: queried for duplicate `(jurisdiction_id,
  citation)` pairs across all 8 pre-existing `code_node` rows before
  writing anything — zero found. Also confirmed the two named seeded
  statutes' citation strings (`18 U.S.C. § 1001`, `42 U.S.C. § 1983`) are
  byte-identical to what this pipeline's own USLM parser would produce for
  the same provisions, so a future ingestion of Title 18 or Title 42 would
  correctly recognize and reuse those existing rows rather than duplicate
  them (not exercised this pass — scope was Title 1 only — but confirmed
  compatible).

## Verification steps taken (in order)

1. **Connected read-only first** and inspected the live `code_node`/
   `statute_version` schemas and the existing `jurisdiction` table contents
   before any write — confirmed the seeded federal jurisdiction row
   (`a61aff89-6cd7-46a3-a79a-3a7a0f4fa155`) and the two named seeded
   statutes, and the duplicate-citation check above.
2. **Dry-run with explicit rollback** of the full write path (jurisdiction
   find-or-create, code_node dedup, statute_version insert) against the
   real database before any committed write, to validate the SQL itself —
   confirmed it found and reused the existing jurisdiction row, and
   rolled back cleanly (verified by re-querying row counts afterward:
   unchanged).
3. **A note on how this ran in two steps** — while re-verifying the dry-run
   path a second time (testing the actual `cli.py` wiring end to end, not
   just the raw writer functions), I made an error: I assumed wrapping
   `postgres_writer.write_document` in `try/finally: conn.rollback()`
   would make it a dry run, but `write_document` already calls
   `conn.commit()` internally on success — an external rollback after that
   is a no-op. That call used `live=False` (the offline fixture data: Title
   1 Chapter 1 + eCFR Part 1, both previously captured from real live
   fetches during the earlier gap-analysis pass), so what it wrote was
   correct, real content — just a step earlier than I'd planned, and from
   the offline fixture rather than a fresh live fetch. I verified
   immediately afterward that nothing else was affected (jurisdiction count
   unchanged, both seeded statutes' citations unchanged, California/Texas
   row counts unchanged), then went ahead and ran the actual intended live
   fetch per the task (full Title 1 + eCFR Part 1 as of 2026-12-22) — its
   13 `versions_unchanged` count is exactly that earlier write being
   correctly recognized as already-current and not duplicated, which is
   also a working confirmation of the change-detection logic. Flagging
   this plainly rather than quietly describing the run as having gone
   exactly to plan.
4. **Verified via the live API** (`us-law-explainer-production.up.railway.app`)
   after the real write:
   - `GET /jurisdictions` — still exactly 3 rows (federal/US, California,
     Texas), same ids as before — no duplicate jurisdiction created.
   - `GET /jurisdiction/{federal_id}/code` — the new Title 1 tree (all
     chapters/sections/subsections) and 1 CFR Part 1 are present and
     correctly nested.
   - `GET /statute/{id}` for both seeded statutes (18 U.S.C. § 1001, 42
     U.S.C. § 1983) — both completely unchanged: same `current_version` id,
     `effective_date`, `raw_text`, and (for § 1001) its existing
     plain-language summary and demographic-impact annotation all intact.
   - `GET /statute/{id}` for a newly-ingested node (1 U.S.C. § 1) — correct
     citation, raw_text, `status: "active"`, `end_date: null`, as expected
     for brand-new current content; `plain_language_summary: null` (correct
     — this is raw ingested text that hasn't been through the human-review
     pipeline per spec §6, so it should not show a summary yet).
   - `GET /search?q=marriage` — surfaces 1 U.S.C. § 7(a) (the new content,
     including a deep-nested subsection — direct live confirmation that the
     earlier gap-analysis pass's USLM nesting fix works on real production
     data) alongside the pre-existing 42 U.S.C. § 1983.

## What's still true after this (per the brief's ask to flag anything wrong)

Nothing looked wrong. Specifically confirmed *not* broken: no duplicate
jurisdiction, both named seeded statutes byte-for-byte unchanged, state
jurisdictions (California, Texas) untouched, all writes correctly
transactional (the one unintended early write committed cleanly as valid
data, not as a partial/corrupt state).

## Left as-is / not done this pass

- GovInfo and Congress.gov were not run against production (see above —
  scoped narrowly to what was asked).
- No additional U.S. Code titles or CFR parts beyond Title 1 / 1 CFR Part 1
  were ingested — scope was "at least Title 1," not the full corpus.
- `cli.py`'s eCFR live fetch previously hardcoded `date.today()`, which hit
  the same 404 this run did whenever eCFR hasn't published that day's
  snapshot yet. Fixed after hitting it manually for this run: `--live`
  now calls `fetch_titles()` and uses the title's own reported
  `up_to_date_as_of` date instead of assuming "today" works.
