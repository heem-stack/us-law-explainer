# Production ingestion log

## 2026-12-24: New York Penal Law (first real production ingestion)

**What was ingested:** New York Penal Law (`lawId=PEN`), via `NewYorkAdapter`
against the real NY Senate Open Legislation API, loaded into the real,
live Postgres database (Neon project `us-law-explainer`) that
`apps/api` serves from at usalawexplained.com.

**Command run:**
```
python scripts/ingest_state.py NY --law-id PEN --commit
```

**Result:**
| | |
|---|---|
| New jurisdiction created | `New York` (state, abbreviation `NY`), id `9c25a631-d9f7-4d6f-b797-c870348ac8b3` |
| `code_node` rows created | 1000 (898 sections, 77 articles, 20 titles, 4 parts, 1 chapter) |
| `statute_version` rows created | 1000 |
| Rows reused / unchanged | 0 (first ingestion for this jurisdiction) |
| Existing jurisdictions touched | None — federal "United States", California, Texas untouched (verified below) |

**Coverage confirmed complete, not truncated:** the NY Penal Law chapter's
own metadata declares `fromSection: "1.00"` / `toSection: "500.10"`; the
ingested tree's first and last SECTION nodes are exactly `1.00` and
`500.10`, matching that declared range. The total count (1000) looked
suspiciously round at first and was independently re-verified before
proceeding -- confirmed genuine, not a silent API/pagination limit (see
"Bug found and fixed" below for the related investigation).

**Database verification (read-only query, independent of the ingestion run):**
```
jurisdictions: [('federal', 'United States', 'US'), ('state', 'California', 'CA'),
                ('state', 'New York', 'NY'), ('state', 'Texas', 'TX')]
NY code_node count: 1000
NY statute_version count: 1000
CA+TX code_node count: 4 (unchanged from before this ingestion)
```

**Live production API verification** (`https://us-law-explainer-production.up.railway.app`):
- `GET /jurisdiction/9c25a631-d9f7-4d6f-b797-c870348ac8b3/code` — returns the
  full NY Penal Law code tree, correctly nested (title → part → subchapter
  → chapter → section).
- `GET /search?q=penal` — finds NY sections alongside the pre-existing
  California seed data (which is clearly labeled
  `"(fictionalized, illustrative)"` in its own citation/snippet, confirming
  it was untouched test/seed data, not real statute text, and that it still
  coexists correctly with this ingestion).
- `GET /statute/5a4aa7e0-1cd2-433a-a08e-e647897387f6` (NY Penal § 1.00) —
  returns the correct citation, heading ("Short title"), the real statute
  text (`"§ 1.00 Short title.\n  This chapter shall be known as the \"Penal
  Law. \"\n"`), the correct `source_url` pointing to
  legislation.nysenate.gov, and `effective_date: "2014-09-22"` — the
  section's own real `activeDate` from the API, not today's date or the
  ingestion-run date, confirming the per-node effective-date fix (see
  QA_REPORT.md) is correct end-to-end against real data, not just in tests.

## 2026-12-24: text-normalization correction (same-day follow-up)

A web-frontend data-quality report flagged a search snippet containing a
literal two-character `\n` instead of a real line break. Traced to the
source: the live NY Senate API's own `text` field contains literal
backslash+n sequences in place of real line breaks (confirmed directly
against PEN § 40.00 immediately after `json.loads()`, before this client's
own code touches it: `chr(10) in text` is `False`, `chr(92)+"n" in text` is
`True`) -- not a round-trip bug introduced by this pipeline's own string
handling (ruled out explicitly after the federal ingestion workstream
independently checked and ruled out its own parsers).

Fixed with `_normalize_text()` in `sources/ny/client.py`, applied to every
section's raw_text before storage. Re-ran the ingestion to correct the
already-live data:

```
Load result: {'nodes_created': 0, 'nodes_reused': 1000,
              'versions_inserted': 1000, 'versions_unchanged': 0}
```

0 `code_node` rows touched (structure unchanged); all 1000
`statute_version` rows got a corrected replacement, with the old
(unnormalized) rows closed out via `end_date` rather than deleted, per
spec §7's versioning design -- full history preserved, nothing destroyed.

**Verification caveat worth recording:** an initial verification query
used SQL `LIKE '%' || chr(92) || 'n%'` to check for remaining literal
backslash-n sequences and found a suspicious 977/1000 "still affected" --
this was a false positive from Postgres's `LIKE` operator treating
backslash as its *own* default pattern-escape character (so the pattern
was effectively searching for "contains the letter n," not "contains a
literal backslash followed by n"). Re-checked correctly with a Python-level
substring search (`chr(92)+"n" in text`, fetched via a plain `SELECT` with
no `LIKE`): **0 of 1000** current rows contain the artifact. Re-verified
against the live production API (`/statute/{id}` for NY Penal § 5.00) --
real line breaks, no literal `\n`. The federal ingestion workstream had
already flagged this exact `LIKE`-escaping pitfall from its own
verification work; good thing to remember for any future check of this
kind.

## Bug found and fixed during this ingestion

The real NY Senate API serializes a node's child-document collection as
`{"items": [...], "size": N}`, not as a bare JSON list -- the client code
(and its hand-built test fixture, both written from reading the
OpenLegislation source code rather than a confirmed live response) assumed
a bare list. The dry run against the real API failed with
`AttributeError: 'str' object has no attribute 'get'` the first time it was
run, because iterating the wrapper dict directly yielded its string keys
instead of the child document objects. Fixed in
`sources/ny/client.py` (`_child_documents()` now unwraps `{"items": [...]}`,
falling back to a bare list if the shape ever differs) and in the test
fixture (`tests/fixtures/ny_pen_tree.json`, rebuilt to match the real
wrapped shape). This is exactly why the dry run was run against the real
API before any commit was considered, rather than trusting mocked tests
alone for a change this consequential.

A second real bug was caught by `load.py`'s citation-uniqueness check
during a separate rollback-only verification run of the DC adapter (not
part of this NY ingestion, but found in the same pass): two different
"Part A" containers under different DC subchapters produced identical
citations. See `QA_REPORT.md` / the `load.py` commit for that fix.

## Process followed (for the record)

Given this writes to a live, publicly-served database for the first time:
1. Read-only schema/data check against the real database before writing
   any load code around assumptions.
2. Built `load.py` with strict transaction discipline: it never calls
   `conn.commit()` itself.
3. Validated the full pipeline against the real schema using
   rollback-only transactions (proven safe with the DC adapter first,
   since it needs no API key) -- caught and fixed the DC citation
   collision this way, with zero data persisted.
4. Asked the user directly (not just the coordinating peer session)
   before running anything against production, given a peer cannot
   authorize a production write the user hasn't approved.
5. Dry-ran the real NY adapter against the real database -- this is what
   surfaced the `{"items": [...]}` bug above, before any commit.
6. Investigated the suspiciously-round 1000-node count before reporting a
   result, rather than assuming it was correct.
7. Got explicit user sign-off on the exact dry-run result before running
   with `--commit`.
8. Independently re-verified the committed result via a fresh read-only
   DB query and the live production API, rather than trusting the
   script's own printed output alone.
