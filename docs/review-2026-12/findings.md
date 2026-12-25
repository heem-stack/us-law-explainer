# Code review, December 2026: findings and fixes

Reviewed commit: `1f4b2b3`. Every source file was read. Status words: **Fixed** (changed and tested here),
**Replaced** (the old federal and state loaders were deleted;
`apps/ingestion/engine` does their work), **Open** (needs a decision or people).

## How the review was done

1. Read every source file against `mvp-tech-spec.md` and `design-system.md`.
2. Reproduce the reported fault (on-page buttons that do nothing) and find its cause.
3. Write 44 claims about the code in `rating-sheet.csv`. Claude, Codex and Python checks each answered true or false.
4. Research what the tool lacks for its topic.
5. Fix, with tests, then click through every page in a browser.
6. Join the new law engine's database and search, and test again.

## Why the buttons seemed dead

The links worked but led to empty pages. On the old build with local data, 5 of 5 topic cards, 49 of 52 state links
and 13 of 15 federal law links went nowhere useful. The live site was not checked.

## Agreement between the raters

| Pair | Same answer | Cohen's kappa |
| --- | --- | --- |
| Claude and Codex | 43 of 44 | 0.94 |
| Claude and Python, first run | 42 of 44 | 0.88 |
| Codex and Python, first run | 41 of 44 | 0.82 |
| Claude and Python, after correction | 44 of 44 | 1.00 |
| Codex and Python, after correction | 43 of 44 | 0.94 |

- Codex worked alone, from the project folder, and did not see the other answers.
- Claude wrote both the claims and the Python checks, so those two are not fully independent. The first-run figures are
  the fair ones. Two Python checks (R32, R34) tested the wrong thing and were corrected; both sets of answers are kept.
- R12 (search without JavaScript): Codex was partly right. The form worked on the search page but not on the home page,
  so the claim was too broad. The form now works on both.
- Run `python agreement.py` to recompute.

## Claims that were true, and what was done

| Id | Problem | Status |
| --- | --- | --- |
| R01 | A law without a reviewed summary showed "not found" | Fixed: the law's text always shows |
| R02 | When the API was down, the page said the law did not exist | Fixed: a separate error page with a retry |
| R03 | Every topic card led to an empty page | Fixed: topics run a curated search |
| R04 | Titles and chapters could not be opened | Fixed: each is a page listing what is inside |
| R05, R28 | Search always said "Active", even for repealed laws | Fixed: real status and rulings in results |
| R06 | Search left the state's name blank | Fixed |
| R07 | Source link with an empty address | Fixed: shown only when there is an address |
| R08 | Dates could show one day early | Fixed |
| R09 | A newer "upheld" ruling hid an older strike-down | Fixed: all rulings shown, strike-downs lead |
| R10 | No way to see earlier versions | Fixed: "Versions We Have" list |
| R11 | Searching again dropped the chosen state | Fixed |
| R12 | Search form without JavaScript | Fixed on every page (see above) |
| R13 | County and city notice never appeared for a search | Fixed |
| R14 | Pause restarted read-aloud from the beginning | Fixed: pause, resume and stop |
| R15 | "3th-grade" | Fixed |
| R19 | A nonsense word returned laws | Fixed in the new search |
| R20, R21 | Search ignored headings, and "18 USC 1001" found nothing | Fixed in the new search |
| R24 | The API ignored the topic the website sent | Fixed |
| R26 | Reviewer names and internal notes were public | Fixed |
| R27 | Links between laws were stored but never shown | Fixed: "Related Laws". No loader fills them yet (Open) |
| R29 | Made-up test laws could be loaded into production | Fixed: the script refuses, and a removal script exists |
| R31 | The review tool had no login | Fixed: it will not start on a shared database without one |
| R32 | AI drafting was an empty stub | Fixed: drafting works, and a person must still approve. Not yet run against the live AI service |
| R33 | A rejected summary came back to the queue | Fixed: separate rejected list |
| R34 | A failed form lost what the editor typed | Fixed |
| R36 | The disparity form wanted a raw database id | Fixed: look up a law by citation |
| R38 | The Maryland loader cannot be run from its script | Replaced |
| R39 | The federal loader needs a package it does not list | Replaced |
| R40 | A repeal with unchanged text was not recorded | Replaced |
| R42 | Nothing reloads the laws on a schedule | Open: one command reloads safely, but it needs a machine that can reach the live database |
| R43 | No automatic checks on GitHub | Added: `.github/workflows/ci.yml` |
| R44 | No browser tests | Fixed: `apps/web/e2e`, on desktop and phone sizes |

Claims that were false, so nothing needed fixing: R16, R17, R18, R22, R23, R25, R30, R35, R37, R41.

## Extra problems Codex found

| Problem | Severity | Status |
| --- | --- | --- |
| A text that has not taken effect yet could show as current | Medium | Fixed on law pages and in search |
| Copy dates shown as "effective" dates | High | Fixed: the page says "Text as of" unless the source gives a real date |
| Search by meaning used made-up vectors | High | Made-up vectors removed. Search by meaning, asked for in the spec, is not built (Open) |
| Search ignored plain-language summaries | Medium | Fixed in the new search |
| US Code sections with subsections had no full text | High | Replaced: 51,583 whole sections |
| GovInfo documents merged by citation | High | Replaced: not loaded, since they are not current law |
| Proposed rules and notices stored as active law | High | Replaced: not loaded, since they are not current law |
| Federal loader only covers title 1 | High | Replaced: every title |
| Only New York, Michigan, Maryland and DC loaders | High | Replaced: all 50 states and DC |
| Federal regulations lose tables and appendices | High | Replaced: checked against eCFR's own listing, none missing |
| Reloading never updated headings, order or links | Medium | Replaced |
| No check of source files against their format | Medium | Replaced: checksums, expected counts, and a stop when a page changes shape |
| No human fallback when the Maryland loader breaks | Medium | Replaced: no scraper is left; a failed load keeps the laws already held |
| No reading-level switch | Medium | Open: only one reviewed reading level exists, so a switch would do nothing |
| County and city links go to general directories | Low | Open: needs a checked link for each place |

## Also changed

- New "What we have" page listing what is held and missing for each place.
- Credit line and source under every text, as the state-code license requires.
- Links to free legal help in the footer.
- A copy-citation button that says whether it worked.
- Review tool: add a court case, write a summary by hand, edit or delete a disparity finding.
- Unused components, a fake-vector module and an unused package were removed.

## What the tool still lacks for its topic

No source page could be opened during the research, so nothing below should be published as fact without checking.

| Gap | Needs |
| --- | --- |
| Plain-language summaries for most laws | Reviewers. Drafting is now available |
| Definitions of legal terms on the page | A person to approve the wording |
| Spanish, then other languages | A decision and a translator |
| More cited disparity data (sentencing, police, work, school, housing) | An editor to copy each finding from its source |
| "Report an error" | A decision on who answers |
| Verified court rulings at scale | A legal editor. No free, reliable list was found |

## Known limits

- **Made-up data was live.** Checked on 2026-12-25: the live API served the test data, including an invented California
  law and an invented disparity finding on a real law, 18 U.S.C. § 1001. Migration 0005 deletes it.
- An editor can approve their own summary, and the review tool does not limit login attempts.
- The API has no rate limit. Add one at the edge.
- Links to state law sites come from the project's earlier audit and were not opened again.

## Tests

| Part | Result |
| --- | --- |
| API | 95 passed |
| Review tool | 135 passed |
| Law engine | 26 passed |
| Browser, desktop and phone | 37 passed, 1 skipped (a phone-only test on desktop) |
| Cloudflare production build | Completed |

The browser tests ran on seeded test data. Search was also measured on the full 2.1 million sections with
`apps/api/scripts/check_search.py`.
