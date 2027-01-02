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
| 11 | New York Penal Law was listed twice, one copy with odd dates | Fixed for 891 of 898 sections. Migrations 0008 and 0009 deleted the old copies. The other seven (§§ 178.00, 230.05, 230.06, 230.11, 230.32, 230.33 and 240.30) turned out to hold the current law, in force since 18 December 2026, while the engine's copy had the words before. Migration 0010 moves the current words and their drafts onto the engine's section and gives the engine's section its history; migration 0011 removes what is left of the first copy |
| 12 | The federal list mixed U.S. Code and C.F.R. titles under the same names, with two empty leftovers | Titles read "18 U.S.C." and "18 C.F.R." (migration 0008). The old "1 CFR Part 1" is gone too (migration 0009) |
| 13 | The coverage page said we hold all of Hawaii's laws, and did not name Kentucky's gaps | Both are marked partial, with the missing chapters named |
| 14 | The list of places read the whole law table each time, on every search page. That took about 4 seconds on the private copy and about 0.4 on the live API | It uses an index: about 0.1 seconds on the private copy |
| 15 | "VA disability benefits" and "VA loan" were read as Virginia | They now mean Veterans Affairs. "Burglary VA" still means Virginia |
| 16 | Everyday searches took 2 to 8 seconds at the live API, and now take 1.5 to 2 when repeated and up to 7.6 the first time. Each made about 17 trips to a database that is far from the API, and one step read thousands of whole laws | 8 trips or fewer in most cases, and that step ranks 1,000 laws, not 3,000. See Speed |

Migration 0008 changed the live database. It was written to **delete** the duplicate New York sections and empty containers, and
removed 55 of the 898 old New York ones; migration 0009 removed 836 more. It never deletes a section that has a summary, ruling or finding. Undoing the migration does not bring the deleted rows back.

## Speed

A copy of the database with 80 milliseconds of delay added stood in for the live one. Times are for the API alone, with
the data already in memory:

| Search | Released code | With the fixes |
| --- | --- | --- |
| eviction notice | 1.64 s | 0.86 s |
| minimum wage | 1.58 s | 0.80 s |
| dog bite | 1.47 s | 0.78 s |
| 18 USC 1343 | 0.85 s | 0.51 s |

**Second round.** Same copy and same delay, after the changes below:

| Search | After the first round | Now |
| --- | --- | --- |
| eviction notice | 0.88 s | 0.48 s |
| minimum wage | 0.79 s | 0.44 s |
| dog bite | 0.79 s | 0.44 s |
| 18 USC 1343 | 0.50 s | 0.34 s |

With nothing in memory and no delay, twelve searches read 55% less from disk, and the slowest took 0.5 seconds, not 1.5.

- A plain search makes 4 trips to the database. The steps, the fallbacks and the search by meaning go as one.
- The step that reads whole laws only runs when the headings found fewer than 20.
- The website asked for the list of places before every search. It now keeps it for ten minutes.

The first search for a phrase stays slower than a repeat, because the database must read laws from disk.
The API ran in Amsterdam while the database is in Ohio. On 26 December 2026 it moved to US East (Virginia) in Railway,
which more than halved the API's own times: "dog bite" went from 1.02 to 0.41 seconds and "minimum wage" from 1.11 to 0.40.

## Real people's questions

The searches above were ours, and so were the 80 "unseen" questions in `check_search.py`. We added everyday words that
raised those 80 from 39 found to 52, but whoever chose the words had read them, so that rise proves little. So we took
random questions that name a state from a public set of legal-advice posts, and wrote down the right law for each before
searching. The first 67 were for practice. The other 92 were held back until the code was finished:

| 92 held-back questions | Right law first | In the first 3 | In the first 10 |
| --- | --- | --- | --- |
| Before | 31 | 42 | 59 |
| After | 37 | 49 | 66 |

About a quarter still miss. Long stories, and words the law never uses, are the main causes. What the practice questions showed:

| Problem | Fix |
| --- | --- |
| "Landlord" also searched for "lessor", which found laws about leasing equipment | It no longer does |
| "Question about", "advice", "please help" were searched for | They are left out |
| "Oregon, County of Washington" and "[MI] ... registered in Illinois" searched the wrong state | Counties are ignored, and a place in brackets wins |
| The search by meaning did not know what the law calls an everyday word | It gets the law's words too, and counts as much as the words |

`posts.json` lists the posts and the law expected for each. The posts themselves are in the
`jonathanli/legal-advice-reddit` set on Hugging Face (test split), matched by `id`; search for the title.

## Live check of the second round (26 December 2026)

All 100 searches were run again on the live site after PR 13. No errors.

| | Right law first | First 3 | First 10 | Typical results page |
| --- | --- | --- | --- | --- |
| At the start | 46 | 60 | 71 | 2.9 s |
| After PR 11 | 69 | 80 | 89 | 2.1 s |
| After PR 13 | 70 | 84 | 90 | 1.5 to 1.6 s |
| After moving the API to Virginia | 70 | 84 | 90 | 1.0 s |

Counts are out of the 93 searches with one expected law. A few moved down within the first ten, such as "eviction in
Florida" (4th to 10th).

## Still open

Seven old New York sections still show beside the newer ones (bug 11).

| Search or problem | Why |
| --- | --- |
| Car insurance in Hawaii | Our source lacks chapters 412, 431, 432, 490 and 560. We need another source |
| Kentucky chapters 14A, 154, 224, 271B, 286, 304, 355 and 386B | Same |
| Seat belt law in New Hampshire (265:107-a) | Our source does not provide this section |
| Child support calculation in Indiana | Found, but lower than it should be |
| Landlord shutting off utilities in Utah | Found, but far down the list |
| North Carolina "§ 8C-1, Rule 1005" typed in short form | Not first |
| About 45 headings contain hidden hyphens ("gen-erally") | Comes from the source text. Not fixed |

## Run it again

From this folder, with Playwright installed: `node run.cjs https://usalawexplained.com out.json`

## Third round: the main law, state by state (26 December 2026)

The 100 searches missed something, because few of them were as short as "security deposit Texas". 17 everyday topics
were tried in every state and D.C. where we hold the main law, 684 searches in all, on the private full copy.

| Main law of the state | First | First 3 | First 10 |
| --- | --- | --- | --- |
| Before | 210 | 350 | 476 |
| After | 684 | 684 | 684 |

The fix is a list, `apps/api/app/services/state_laws.py` (now `main_laws.json`), so the "after" row is true
by design and is not a measure of how the search does on other questions. Each law was checked against its own heading or text. On questions the list was
not made from:

| Set | First, before and after | First 3 | First 10 |
| --- | --- | --- | --- |
| Older questions (93) | 69, 77 | 84, 88 | 88, 90 |
| The live test (88) | 68, 77 | 80, 84 | 85, 86 |
| Real posted questions, practice (67) | 26, 28 | 41, 42 | 48, 48 |
| Real posted questions, held back (92) | 37, 38 | 49, 50 | 66, 66 |

So it helps short searches a lot and long stories hardly at all. Also tried and dropped, because they gained on one set
and lost on another: re-ranking the first 40 or 80 results by meaning, and reading 300 results by meaning, not 100.

Also fixed:

- "N.C. § 8C-1, Rule 1005" and other dotted state names (S.C., N.D., S.D., N.H., N.M., R.I., W. Va.) now name the state.
- "Utah landlord shut off my utilities" now finds Utah Code § 78B-6-814 first.
- 66 headings kept a printer's hyphen that does not show ("em-ployer"), so a search for the word missed them.
- New York Penal Law § 400.00 gains a sentence the state added. The whole Penal Law was compared with the state's own
  copy; with that and the seven sections above, no other wording differs. The rest of New York's laws are still as
  collected on 28 November 2026 and were not compared.

Migration 0008 removed 55 old New York sections without comparing their words. That comparison has now been done, and
the only current text missing afterwards was the § 400.00 sentence.

Still open: some states' main law is not in our data, though the sections around it are. Drunk driving is missing for
Hawaii (291E-61), Kentucky (189A.010), Nevada (484C.110), Oklahoma (47-11-902) and Rhode Island (31-27-2), and Kansas
lacks most of its criminal code. The law engine's thread has the list.

## Fourth round: stories, not keywords (26 December 2026)

People describe what happened to them, and the words of a story are rarely the words of the law. The search now
recognises 152 everyday topics by their ideas, in any order ("landlord" with "won't fix", "boss" with "last paycheck"),
and puts the state's main law on each in front. `apps/api/app/services/main_laws.py` holds the ideas,
`main_laws.json` the 6,462 citations: 5,380 pairs of a topic and a state. Federal law leads where only federal law
decides, as with copyright. Each citation was looked up in our own copy and its heading or text checked for the topic.
Nobody has read all of them against the law, and a law we do not hold is left out.

Real posted questions, on the private full copy. The answers were written down before the search ran, except where noted:

| Set | First, before and after | First 3 | First 10 |
| --- | --- | --- | --- |
| Fresh set A (128) | 46, 74 | 63, 88 | 82, 96 |
| Fresh set B (121), after fixing what set A showed | 43, 74 | 56, 82 | 75, 93 |
| Set B again, after fixing what it showed | 83 | 92 | 101 |

**The fair number is set B's 93 of 121 (77%), against 75 (62%) before.** The last row was tuned on the same questions.
Sets the topics were partly made from:

| Set | First, before and after | First 3 | First 10 |
| --- | --- | --- | --- |
| Older questions (93) | 77, 85 | 88, 92 | 90, 92 |
| Everyday questions (80) | 39, 71 | 47, 76 | 55, 80 |
| The live test (88) | 77, 75 | 84, 85 | 86, 86 |
| Posts read in round three (92) | 38, 72 | 50, 83 | 66, 90 |

Every topic named with its state finds its main law in the first 3 (5,380 of 5,380, first for 5,331), which is so by
design. A few narrow searches ("petit larceny New York") now show the general law first and the narrow one second.

Also fixed:

- A law named in the middle of a sentence ("charged with penal code 459 in California") was not looked up. It now comes
  first. "Section 8" housing is not taken for a law.
- "Marylander", "Texan" and the like name the state.
- When a state had no law of its own on overtime, pay or unsafe work, only near misses were shown. Federal law now leads.

Still open. Stories that give no topic ("Fired in Florida", "Need advice") find little. Laws we do not hold cannot be
found: Hawaii car insurance, New Hampshire seat belts, most of Kansas's criminal code and landlord act, and
Pennsylvania's laws outside its consolidated statutes. The law engine's thread is loading
the first of these.

Live since 26 December 2026, and tested there the same day:

| Set, on the live site | First | First 3 | First 10 |
| --- | --- | --- | --- |
| The 100 searches (93 with a known answer) | 80 | 89 | 91 |
| Fresh set B (121) | 81 | 93 | 101 |

No page failed. The typical results page took 1.0 s, the slowest 2.8. The two of the 93 not found are the Hawaii and New
Hampshire laws above.

One slip came with this round: the page still said "we only searched Texas law" when a federal law was in the list.
It now says when federal law was included.

## Fifth round: the newly loaded state laws (27 December 2026)

The law engine loaded the statutes that were missing for Hawaii, Idaho, Kansas, Kentucky, Nebraska, Nevada, North Dakota,
Rhode Island and South Dakota. Checked on the live site before any change here:

| Search | Before the laws were loaded | After |
| --- | --- | --- |
| Do I need car insurance in Hawaii | not held | found, but not the main law first |
| Trespassing in Kansas | not held | first |
| Drunk driving in Kentucky | not held | first |
| Drunk driving in Hawaii | not held | second |
| Seat belts in New Hampshire, homeschooling in Tennessee | not held | still not held |

Fixed:

- 576 of the new laws are listed as the main laws of their topics (451 topics that had no law for that state). Each was
  looked up on the live site and its heading read; laws on another subject, repealed or not held were left out.
- A state citation copied the way we write it ("Okla. Stat. tit. 47, § 11-902") was read as loose words, so a law we do
  not hold brought up others that share its numbers. It is now looked up exactly (all but a few unusual codes, such as New York court acts), and the page
  says no matching law was found.
- State regulations are found by the short names people use: "WAC 296-155-716", "NAC 449.364", "LAC 33:V.5117",
  "18 AAC 60.200", "K.A.R. 28-1-2", "Rule 64B8-9.007, F.A.C." and others, for the 23 states whose rules we load. Before,
  these brought up unrelated federal rules. More than 3,000 rule citations taken from the live site, from all 23 states, are read back exactly (one is not).
  This part cannot be tried on real rules until it is live, because the local copy holds none.
- Kansas numbers with a comma ("K.S.A. 58-25,108") were cut at the comma.

The 739 earlier questions, asked of the same local copy, give the same results as before, but for one: the Kansas furniture warranty question finds its
law third instead of second.

Live since 2 January 2027, and tested there the same day:

- The 100 searches (93 with a known answer): right law first 81, first 3 91, first 10 92. No errors, typical page 1.2 s,
  slowest 5.2 s. The one miss is the New Hampshire seat belt law, which we do not hold.
- 456 topic searches for the nine states ("security deposit in Kansas"): the main law came first in all 456, by design.
- 138 rules from 23 states, typed with their short names: all 138 first.
- "Okla. Stat. tit. 47, § 11-902", which we do not hold, now finds nothing instead of unrelated laws.
- A first run, started as the new version was going live, had 38 of 100 pages say the law database could not be reached.
  The rerun minutes later had none. The likely cause is the switch to the new version, which was seen before.

Still not held: New Hampshire seat belts, Tennessee homeschooling, Okla. Stat. tit. 47, § 11-902.
