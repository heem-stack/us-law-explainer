# QA pass: gap analysis + remediation (apps/ingestion/state)

Full read of every file in this package, a gap analysis against
`docs/mvp-tech-spec.md` §2/§7, a systematic hunt for dead/ghost/inconsistent
code, and an independent cross-check with `codex exec` (installed,
`codex-cli 0.154.0`) for inter-rater reliability. 10 real bugs and 6
dead-code findings confirmed and fixed directly in code; test suite grew
from 17 to 39 tests, all passing, plus live sanity checks against the real
MI and DC sites after the fixes (NY's live check needs an API key not
present in this worktree — see below).

## Method

1. Read every non-generated file in the package (33 files: `audit/`,
   `src/state_ingestion/**`, `tests/**`, config files) directly, not a skim.
2. Grepped for every defined class/function/constant to find ones with zero
   callers outside their own module/docstring.
3. Ran `codex exec` against the package with an independent prompt asking
   for dead code, incomplete implementations, and outright bugs, without
   showing it this document or my own findings first.
4. Cross-referenced codex's findings against my own reading; several
   overlapped (confirms both passes are seeing real things, not false
   positives), and codex caught several real bugs my own pass missed.
5. Fixed everything I could verify and reasonably scope to this pass;
   documented the rest as out-of-scope with why.

## Bugs found and fixed

| # | File | Bug | Found by | Fix |
|---|---|---|---|---|
| 1 | `sources/ny/client.py` | Citation built `"NY {lawName} Law § ..."` but `lawName` (e.g. "Penal Law") already contains the word "Law" → `"NY Penal Law Law § 1.00"`. The existing test asserted the *buggy* output. | both | Drop the redundant `" Law"` suffix; citation is now `f"NY {law_name} § {...}"`. Test updated to assert the corrected string. |
| 2 | `sources/ny/client.py` | `IRStatuteVersion.effective_date` was set to `as_of or date.today()` for **every** node in a law chapter, ignoring each node's own `activeDate` field in the API response — meaning two sections last amended on different dates got the same (wrong) effective date. | codex | Parse each node's own `activeDate` and use it as `effective_date`; fall back to `as_of`/today only when a node has none. Added `test_fetch_law_uses_each_nodes_own_active_date` and `test_fetch_law_falls_back_to_as_of_when_node_has_no_active_date`. |
| 3 | `sources/ny/client.py` | `list_laws()`: `payload.get("result", {}).get("items", payload.get("result", []))` — if the API's `result` is itself a bare list (not `{"items": [...]}`as assumed, and this was never confirmed against a live call), `.get("items", ...)` on a list raises `AttributeError`, crashing. | codex | Check `isinstance(result, list)` first; handle both shapes. Added tests for both envelope shapes. |
| 4 | `sources/dc/adapter.py` | `_flatten_container`'s section-identifier line hardcoded the literal string `"/dc/code/title/{num}"` instead of using the actual container path it had just built (the function never received `title_number`) — every section across every title collapsed onto the same identifier prefix regardless of which title it came from. Harmless in practice only because DC's own section numbers (e.g. "1-101") already encode the title number, but the identifier didn't reflect the hierarchy it claimed to. | me | Build the section identifier from the already-correct `identifier` (the container path), e.g. `f"{identifier}/section/{section['num']}"`. Verified against the real site: DC Title 1 now produces 305 nodes with correctly nested identifiers like `/dc/code/title1/1/15/XVIII/section/...`. |
| 5 | `sources/dc/client.py` | `_child_text()` returned only `child.text` — the text *before* an element's first child — so any inline markup inside a matched element (e.g. a `<cite>` embedded directly in `<text>` for an inline cross-reference) silently dropped everything from that point on. | codex | Use `"".join(child.itertext())` to capture all descendant text. Added `test_child_text_captures_nested_inline_markup`. |
| 6 | `sources/dc/client.py` | Iterating `container_el`'s children and calling `etree.QName(child)` without filtering out XML comments/processing instructions — lxml represents a comment's `.tag` as a non-string factory function, and `QName()` raises on it, crashing on any container/section file that happens to contain an XML comment (plausible for hand-maintained legislative XML). | codex | Added `_is_element()` guard (`isinstance(child.tag, str)`), applied both in `_child_text` and in `_walk`'s child iteration. Added `test_child_text_skips_xml_comments` and `test_walk_title_skips_comment_nodes_in_container_tree`. |
| 7 | `sources/md/scraper.py` | `re.sub(r"\bNext\b", "", full_text)` stripped **every** occurrence of the word "Next" out of the flattened statute text to remove nav-button chrome — including the common legal phrase "Next of kin," which appears throughout probate/estate statutes. | codex | Remove the actual `<button class="...sub-navbar-button...">` elements from the DOM before extracting text, instead of regex-stripping a word that can legitimately appear in statute text. Added `test_parse_statute_page_preserves_next_of_kin_in_body_text`. |
| 8 | `sources/md/scraper.py` | `re.sub(r"Validation.*$", "", full_text, flags=re.DOTALL)` deleted everything from the first occurrence of the substring "Validation" to the end of the string — on an *unverified* assumption that validation-widget chrome lives inside `#StatuteText` (it doesn't, per the real confirmed sample). Any statute whose text happened to contain the word "Validation" (contract/notarial/voter-ID validation statutes are plausible) would have had its entire remaining text silently deleted. | codex | Removed this strip entirely — it was speculative and never actually needed against the confirmed sample. |
| 9 | `sources/md/scraper.py` | `text_content()` on a `<br>`-separated fragment joins the text before and after each `<br>` with **no separator** (`"foo<br>bar"` → `"foobar"`) — the parser happened to work on the one confirmed sample only because Maryland's own `&nbsp;` padding around subsection letters coincidentally supplied whitespace at every `<br>` boundary. | codex | Give each `<br>` an explicit `"\n"` tail before calling `text_content()`, so correctness doesn't depend on incidental padding. Added `test_parse_statute_page_inserts_separator_across_br_tags`. |
| 10 | `sources/md/scraper.py` | When the `"§<section>."` marker wasn't found in the page text, the code fell back to treating the **entire** `#StatuteText` container's text as the statute body — meaning an error page, a changed layout, or any unexpected content would silently ship as if it were real statute text. | codex | Raise `MarylandScrapeError` instead. Added `test_parse_statute_page_raises_when_no_section_marker_found`. |
| 11 | `sources/ny/adapter.py`, `sources/mi/adapter.py`, `sources/dc/adapter.py` | `self.law_ids = law_ids or DEFAULTS` (and the chapter/title equivalents): passing an explicitly empty list `[]` (e.g. "fetch nothing, I filtered down to zero items") is falsy in Python, so it silently fell back to the full default set instead of respecting the empty selection — inconsistent with Maryland's adapter, which has no such fallback. | codex | Changed to `law_ids if law_ids is not None else DEFAULTS` in all three. |
| 12 | `src/state_ingestion/config.py` | `env_file=".env"` resolves relative to the process's **current working directory**, not this package's location — so it silently failed to load the repo-root `.env` whenever the process wasn't started from the repo root, which includes this very package's own documented setup instructions (`cd apps/ingestion/state` first, per README.md). | codex | Resolve an absolute path via `Path(__file__).resolve().parents[5] / ".env"`, independent of cwd. Verified the path arithmetic resolves to the actual repo/worktree root. |

## Dead/ghost code found and removed or wired in

| Item | File | Disposition |
|---|---|---|
| `adapter_base.py`'s docstring referenced `fetch_code_node_tree()` and `fetch_statute_text()` methods that have never existed — the real (and only) abstract method is `fetch()`. | `common/adapter_base.py` | Fixed the docstring to match the actual interface. |
| `StateAdapter.jurisdiction()` was defined but had zero callers — all four adapters independently duplicated `IRJurisdiction(name=self.state_name, abbreviation=self.state_abbr)` inline instead of calling the base class's own helper for exactly that. | `common/adapter_base.py` + all 4 adapters | All four `fetch()` implementations now call `self.jurisdiction()`; removed the now-unused `IRJurisdiction` import from `ny/adapter.py`, `mi/adapter.py`, `dc/adapter.py`, `md/adapter.py`. Added `tests/test_adapter_base.py` covering the helper directly. |
| `_NS = {"xi": "http://www.w3.org/2001/XInclude"}` in `dc/client.py` — never referenced (XInclude resolution is done via local-name matching, not this namespace map; a leftover from an earlier approach). | `sources/dc/client.py` | Removed. |
| `DcCodeError` — defined, never raised anywhere. | `sources/dc/client.py` | Now raised in `_get_xml()` when a fetched document's root element isn't the expected `<container>`/`<section>` tag, mirroring `mi/client.py`'s `MichiganApiError` pattern. Added `test_get_title_index_raises_on_unexpected_root_element`. |
| `MARYLAND_ARTICLES: dict[str, str] = {}` — an empty placeholder with zero consumers anywhere in the codebase; nothing ever read from it. | `sources/md/scraper.py` | Removed; folded its documentation note into the module docstring instead of keeping a dead variable to "document" the gap. |
| `selectolax` and `python-dotenv` declared as dependencies in `pyproject.toml` but never imported anywhere in the package. | `pyproject.toml` | Removed both. Re-ran `pip install -e ".[dev]"` and the full test suite after removal — nothing broke. |
| `NySenateClient.list_laws()` and `.get_document()` were defined with zero test coverage (only referenced in comments/docstrings, never called from the adapter or any test). | `sources/ny/client.py` | Not dead (legitimate public API surface for future enumeration/point-lookup use), but untested. Added 3 tests covering both. |
| `sources/legiscan/client.py` had **zero** test coverage at all — every method (`get_session_list`, `get_master_list`, `get_bill`, `search`, `enacted_bills_since`) was unexercised. | `sources/legiscan/client.py` | Added `tests/test_legiscan_client.py`, 7 tests covering every public method including the error path and the `search()` result-filtering logic (which drops non-numeric keys like `"summary"` from LegiScan's envelope). |

## Known limitation reviewed, not changed

`sources/mi/adapter.py` / `mi/client.py`: every Michigan `MCLStatuteInfo`
entry (both act-level containers and their nested children) is labeled IR
`node_type="section"` regardless of actual depth, and `_statute_text()`
only extracts descriptive fields (`LongTitle`, `Commentary`, etc.), not a
confirmed "this is the individual section's body text" element — the one
real sample fetched (Chapter 5, mostly repealed) never showed that element.
Codex independently flagged this too. I did not guess at a fix here: the
module docstring already states this caveat explicitly and tells the next
person to re-verify against a chapter with live section text before
trusting this for more than structure/citation extraction. Inventing a
mapping without evidence would be worse than leaving the honest gap marked.

## Gap analysis vs. `docs/mvp-tech-spec.md` §2/§7 (re-verified, plus 2 new)

Re-verified the gaps already documented in README.md (still accurate):
unverified audit entries (12/51), only 4 states have adapters (NY/MI/DC/MD
of 50+DC), no `normalize.py`/load step into Postgres, LegiScan not wired to
trigger re-ingestion. Two more, found on this pass:

1. **No orchestrator wiring at all.** §7 calls for "Airflow or Dagster" to
   run the per-state adapters on a schedule and track freshness. Every
   adapter here is a standalone class a caller must invoke manually — there
   is no scheduling, no "is this state's data fresh" tracking, nothing. This
   is a substantial build, reasonably out of scope for a single QA pass; a
   `normalize.py`/load step (already a known gap) would need to exist first
   anyway, since there's nothing to run on a schedule yet. Flagging it as
   its own future workstream rather than attempting it here.
2. **No "human-curation fallback queue."** §7 explicitly requires one "when
   a scraper breaks," presumably integrating with `apps/review` (owned by a
   sibling workstream, not this one). None of the Tier B scraper work here
   (Maryland) has any failure-escalation path beyond raising a Python
   exception. Cross-team dependency — flagging for coordination rather than
   building a review-queue integration unilaterally.

Both are out of scope for "fix what exists" (they're new systems to build,
not bugs in what's here) and are recorded for the group rather than
attempted.

## Operational note (not a code bug)

This worktree (`apps-ingestion-state-v2`, used for the branch-contamination
workaround documented in the earlier handoff note) has no `.env` file —
expected, since `.env` is gitignored and `git worktree` doesn't copy
untracked files from the main checkout. The `config.py` path-resolution fix
above is correct regardless (verified the arithmetic resolves to this
worktree's own root), but live testing against NY's API wasn't possible
from here without copying a key in. MI and DC were both live-tested
successfully post-fix (DC against the real, much larger Title 1 tree: 305
nodes, not just the small test fixture).

## Test suite

```
37 -> 39 tests, all passing (adapter_base.py tests added after this count)
```

Before this pass: 17 tests. After: 39, covering every bug fix and every
piece of previously-dead code that was wired in instead of removed. Ran
`pip install -e ".[dev]"` fresh after removing unused dependencies to
confirm nothing broke.
