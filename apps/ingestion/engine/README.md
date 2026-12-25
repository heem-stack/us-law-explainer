# Law data engine

Loads current US law into the API's database, keeps every earlier version, and
records what is covered and what is not.

```
pip install -e ".[dev]"
export API_DATABASE_URL=postgresql://user:password@host/db   # migrated with alembic first
law-engine load US             # Constitution, U.S. Code, CFR (about 800 MB from the official sites)
law-engine load all            # those and every state code (about 2 GB, each file checksum-verified)
law-engine coverage            # rebuild and print the coverage record
```

Run it again whenever you like. A second load of the same edition changes
nothing; a newer edition adds versions, closes the old ones and keeps ids.

The live database is loaded by the "Load laws" GitHub workflow, by hand or
monthly for federal law. See `docs/infra-deployment.md`.

| Body of law | Source | Official? |
|---|---|---|
| U.S. Constitution | House Document 110-50, Government Publishing Office | yes |
| U.S. Code, court rules, reorganization plans | uscode.house.gov, all titles | yes |
| Code of Federal Regulations | ecfr.gov, all titles | yes (the printed CFR is the legal edition) |
| Codes of 50 states and DC | MayaClerk Open Law, 2026-Q4, CC BY 4.0 | no; credit is required and shown |

**Not covered:** state constitutions, state regulations, the five territories,
local law, court opinions, session laws not yet codified, and the state sections
the publisher holds back. `src/law_engine/catalog.json` lists the gaps for each
place, and `GET /coverage` serves them.

## How it works

`source -> LawRecord -> checks -> staging tables -> one merge per place`

- One row per whole section, as published, never cut into pieces.
- Records with no text, a repeated identifier or a failed checksum are refused
  and counted. Doubtful ones load with a warning.
- Each place loads in one transaction, so readers never see half a code. A load
  that would drop more than 5% of a place's sections stops
  (`--max-shrink` allows it).
- A section missing from a new edition is closed as `absent_from_source`. We do
  not call it repealed, because the source did not say so.
- `effective_date` is a real effective date only when `effective_date_basis` is
  `source`; otherwise it is the day the text was copied.
- Coverage compares what loaded with the publisher's own count. For the CFR that
  is eCFR's structure listing, which our parser does not produce.

To add a source, write a class with `.release` and `.records()` in
`src/law_engine/sources/` and name it in `cli.py`.

`python scripts/compare_dc.py CLONE` compares the loaded DC code with the DC
Council's own published XML.
