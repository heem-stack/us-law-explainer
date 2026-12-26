# 100 searches across the United States: bugs and fixes

December 26, 2026. The 100 searches cover all 50 states, D.C., Puerto Rico, Guam, federal law, citations, filters,
topics, typing slips and nonsense. They are in `searches.json`, and the result of each is in `results.csv`.
Each was typed into the site in a real browser, and one result was opened.

## Results

93 searches have a known right answer. The other 7 check that the page says the right thing.

| | Live site before | Live site with the fixes |
| --- | --- | --- |
| Right law is the first result | 46 | 69 |
| Right law in the first 3 | 60 | 80 |
| Right law in the first 10 | 71 | 89 |
| Pages that crashed or showed an error | 0 | 0 |

How to read these numbers:

- The live site, https://usalawexplained.com, was tested on December 26 before and after the fixes went live. The live
  results with the fixes match the private copy on every search.
- A results page took 2.9 seconds in the typical case before, and 2.1 with the fixes. The slowest took 16.7 before, and 4.5 now.
- The fixes were written with these 100 searches in view, so 89 is a best case. On 80 everyday questions kept aside,
  the right law is in the first 10 for 39, against 38 before. Questions nobody has tuned for still miss about half the time.
- Three expected answers were wrong in the first draft of the list and were corrected. Both columns use the corrected list.

## Bugs fixed

| # | Bug | Fix |
| --- | --- | --- |
| 1 | State citations such as RCW 9A.32.030, ORS 163.115, MCL 750.110 and M.G.L. c. 265 § 1 found nothing useful | The search reads 27 state short forms and several longer styles. In a check of 330 real sections, 328 came first |
| 2 | A.R.S. and C.R.S. citations put another state's law first | Same fix: the short form now decides the state |
| 3 | Typing slips ("security deposti", "evicton") missed the law | Slips are mended, and the page says what it searched for. Words in quotes are left alone |
| 4 | Lowercase state codes ("dui laws in tx") were ignored | They are read as the state when the meaning is clear |
| 5 | Results were limited to a named state while the filter still said "Everywhere we cover" | The page says which law it searched. If the filter and the search name different places, it offers the other one |
| 6 | Searches about Puerto Rico and Guam never said we lack their laws | The page says so |
| 7 | 11 everyday questions missed, such as opening someone's mail, wage garnishment and Miranda rights | New plain-word links, and direct pointers to well-known laws, each checked to exist |
| 8 | Well-known laws were found but pushed down the list | They now lead |
| 9 | "Security deposit California" missed Civ. Code § 1950.5, because California headings are chapter names | Direct pointers for California |
| 10 | Excerpts taken from the middle of a law looked like its beginning | They start with "..." |
| 11 | New York Penal Law was listed twice, one copy with odd dates | **Partly fixed on the live site.** Migration 0008 deleted 55 of the 898 old sections. A safety check held back the other 843, most likely because they have unreviewed summary drafts. Migration 0009 moves the drafts to the newer copy first |
| 12 | The federal list mixed U.S. Code and C.F.R. titles under the same names, with two empty leftovers | Titles read "18 U.S.C." and "18 C.F.R." (migration 0008). One old entry, "1 CFR Part 1", stays because it still holds a section |
| 13 | The coverage page said we hold all of Hawaii's laws, and did not name Kentucky's gaps | Both are marked partial, with the missing chapters named |
| 14 | The list of places read the whole law table each time, on every search page. That took about 4 seconds on the private copy and about 0.4 on the live API | It uses an index: about 0.1 seconds on the private copy |
| 15 | "VA disability benefits" and "VA loan" were read as Virginia | They now mean Veterans Affairs. "Burglary VA" still means Virginia |
| 16 | Everyday searches took 2 to 8 seconds at the live API, and now take 1.5 to 2 when repeated and up to 7.6 the first time. Each made about 17 trips to a database that is far from the API, and one step read thousands of whole laws | 8 trips or fewer in most cases, and that step ranks 1,000 laws, not 3,000. See Speed |

Migration 0008 changed the live database. It was written to **delete** the duplicate New York sections and empty containers, and
removed 55 of the 898 old New York ones. It never deletes a section that has a summary, ruling or finding. Undoing the migration does not bring the deleted rows back.

## Speed

A copy of the database with 80 milliseconds of delay added stood in for the live one. Times are for the API alone, with
the data already in memory:

| Search | Released code | With the fixes |
| --- | --- | --- |
| eviction notice | 1.64 s | 0.86 s |
| minimum wage | 1.58 s | 0.80 s |
| dog bite | 1.47 s | 0.78 s |
| 18 USC 1343 | 0.85 s | 0.51 s |

The first search for a phrase stays slower than a repeat, because the database must read laws from disk.
On the live API, even a citation takes about 1 second, which suggests that the API and the database are in different
regions. The database is in Ohio. The API's region should be checked in Railway, and moved to the eastern United States
if it is elsewhere.

## Still open

| Search or problem | Why |
| --- | --- |
| Car insurance in Hawaii | Our source lacks chapters 412, 431, 432, 490 and 560. We need another source |
| Kentucky chapters 14A, 154, 224, 271B, 286, 304, 355 and 386B | Same |
| Seat belt law in New Hampshire (265:107-a) | Our source does not provide this section |
| Child support calculation in Indiana | Found, but in 15th place |
| Landlord shutting off utilities in Utah | Not found |
| North Carolina "§ 8C-1, Rule 1005" typed in short form | Not first |
| About 45 headings contain hidden hyphens ("gen-erally") | Comes from the source text. Not fixed |

## Run it again

From this folder, with Playwright installed: `node run.cjs https://usalawexplained.com out.json`
