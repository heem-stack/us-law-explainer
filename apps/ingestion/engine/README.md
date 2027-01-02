# Law data engine

Loads current US law into the API's database, keeps every earlier version, and
records what is covered and what is not.

```
pip install -e ".[dev]"
export API_DATABASE_URL=postgresql://user:password@host/db   # migrated with alembic first
law-engine load US             # Constitution, U.S. Code, CFR (about 800 MB from the official sites)
law-engine load constitutions  # state constitutions, from each state's own site
law-engine load regulations    # state regulations, page by page: many hours in all, about 6 for Virginia alone
law-engine load all            # all of those and every state code (about 3 GB, each state code file checksum-verified)
law-engine collect IL-regulations  # only fetch the pages of a slow state, for a load later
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
| Constitutions of 42 states | each state's own site, listed in `state_constitutions.py` | yes (Connecticut: its revisors' working text) |
| Regulations of 27 states: Alaska, Arkansas, Delaware, Florida, Idaho, Illinois, Indiana, Iowa, Kansas, Kentucky, Louisiana, Michigan, Minnesota, Missouri, Montana, Nebraska, Nevada, New Mexico, North Dakota, Rhode Island, South Carolina, South Dakota, Texas, Utah, Virginia, Washington and West Virginia | each state's own site, listed in `state_regulations.py` | yes, unless its `Book` says otherwise (Illinois and South Carolina call their online copies unofficial) |
| Codes of 50 states and DC | MayaClerk Open Law, 2026-Q4, CC BY 4.0 | no; credit is required and shown |
| Sections of those codes that MayaClerk holds back, for Hawaii, Idaho, Kansas, Kentucky, Louisiana, Maine, Nebraska, Nevada, North Dakota, Oregon, Rhode Island, South Dakota, Utah, Vermont (charters and executive orders) and Wyoming | each state's own site, listed in `state_supplements.py` | yes |

**Not covered:** 8 state constitutions, the regulations of 23 states and DC, the five territories,
local law, court opinions, session laws not yet codified, and the state sections
the publisher holds back and we have not read from the state. `src/law_engine/catalog.json` lists the gaps for each
place, and `GET /coverage` serves them.

Reading a state constitution needs `pdftotext` and `pdftohtml` (Debian and
Ubuntu: `poppler-utils`). Old Word and WordPerfect files, which Florida and West
Virginia still publish, also need `antiword` and `wpd2text` (`libwpd-tools`). The 8 that are missing are on sites that refuse or ask
to be left alone by automated readers, or that did not answer. We do not work
around that; the coverage page gives the reason and links to the site.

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

A state constitution is a `Site` in `state_constitutions.py`: where it is and how
its headings look. `constitution_text.py` does the splitting, and `problems()`
lists skipped or repeated section numbers. Set `sections` to the count you
checked; a later load that finds under 97% of it stops.

State regulations are a `Book` in `state_regulations.py`: a reader for that
state's pages, how its rules are cited, and `rules`, the count you checked. A
load that finds under 95% of it stops. Readers report to a `Shelf` the numbers
the state's own contents list names, so a rule that is listed and was not read
shows up as missing instead of vanishing. Before setting `rules`, look for three
faults that raise no error: a heading in a shape the reader does not know, which
makes one rule swallow the next; a cited number at the start of a line, taken for
a new rule; and a live rule named "Expired licenses" or "Reserved parking", taken
for a repealed one.

A section our main source holds back is read from the state in
`state_supplements.py`. A `Site` lists every section the state has in force; the
load asks only for those we lack, puts each after its neighbour, and never
replaces a section we hold. `listed` is the count you checked.

A state too slow for one "Load laws" run is read by the "Collect pages" workflow,
which needs no database (see `docs/infra-deployment.md`).

`certificates/` holds certificates that some sites fail to send along with their
own. They only complete the chain to a root we already trust.

To add another kind of source, write a class with `.release` and `.records()` in
`src/law_engine/sources/` and name it in
`cli.py`.

`python scripts/compare_dc.py CLONE` compares the loaded DC code with the DC
Council's own published XML.
