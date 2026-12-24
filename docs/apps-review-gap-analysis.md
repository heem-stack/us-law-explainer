# apps/review -- gap analysis & remediation report

Project-wide QA pass, scoped to `apps/review`. Full read of every file in the
app (not a skim), a gap analysis against `docs/mvp-tech-spec.md` §6, a
systematic hunt for dead/ghost/incomplete code with special scrutiny on the
safety gates, and an attempt at an independent Codex cross-check (blocked --
see below). Every real finding below was fixed directly in the code and the
fix was verified with a new or updated test. Test count: **25 -> 35 passing**.

---

## 1. The safety-gate audit (the part that matters most)

**Claim to prove:** nothing other than the explicit human-review action in
`app/routers/plain_language.py` or `app/routers/legal_status.py` can ever set
`plain_language_summary.human_reviewed = true` or
`case_statute_impact.verification_status = 'human_verified'`.

**Method:** grepped the entire `app/` and `seed/` trees for every occurrence
of `human_reviewed` and `verification_status`, not just inside the two
routers, to build a complete inventory of every place either field is
written, then checked each one is either (a) a comment/docstring, (b) the
column's own `default=` in `app/models.py`, (c) `seed/seed_data.py` setting
the row to its *unreviewed* starting state (matches the default, not a
bypass), or (d) one of the two router mutation sites -- with no fifth
category found.

**Inventory result -- exactly two mutation sites exist in the whole app:**

| Field | File:line | Guard |
|---|---|---|
| `human_reviewed = True` | `app/routers/plain_language.py:106` | Only inside `if action.decision == "approve":`, and `action` is a validated `PlainLanguageReviewAction` whose `decision` is a `Literal["approve","reject","save_edit"]` |
| `verification_status = "human_verified"` | `app/routers/legal_status.py:117` | Only inside `if action.decision == "verify":`, and only after `_citation_check(impact)` is re-run **in that same request** and confirms `found=True` -- see `app/routers/legal_status.py:104-119` |

Both sites are exercised by `tests/test_gates.py`, which (against a real
FastAPI app + a real, if temporary, SQLite database -- not mocks) proves:

- `test_unreviewed_summary_cannot_become_reviewed_except_via_approve` --
  `save_edit` never flips `human_reviewed`; `reject` never flips it either;
  only `approve` does, and only with `reviewed_by` recorded.
- `test_case_statute_impact_cannot_be_verified_without_citation_confirmation` --
  `verify` is refused (422) with no CourtListener token configured; `verify`
  is refused (422) even with a token configured if the lookup returns
  `not_found`; `verify` succeeds **only** once the lookup returns `found`.
- `test_reject_sets_rejected_not_human_verified` -- `reject` sets
  `verification_status = "rejected"`, never `human_verified`.

**New during this pass:** `test_bogus_decision_value_is_422_and_leaves_state_unchanged`
(added below, alongside the fix it tests) confirms that an invalid `decision`
value -- not just the three/two legitimate ones -- also cannot mutate either
field, closing the one case the existing suite didn't explicitly exercise.

**Conclusion: the gate holds.** No bypass was found. The only real issues in
this area were robustness bugs (an invalid `decision` crashed instead of
cleanly refusing), not safety-gate bypasses -- see Finding 2 below.

---

## 2. Findings and fixes

### Finding 1 (real bug, fixed) -- `code_node_id` crashed with HTTP 500 on any real value

**Where:** `app/schemas.py::DemographicAnnotationCreate.code_node_id` was
typed `str | None`, but `app/models.py::DemographicImpactAnnotation.code_node_id`
is a SQLAlchemy `Uuid`-typed column. A plain Python `str` handed to that
column's bind processor raised `AttributeError: 'str' object has no attribute
'hex'` -- the same class of bug already fixed once before for path params in
this app's history, re-introduced here because this one field was missed.

**Impact:** `POST /review/disparity/new` and `POST /review/disparity/import`
both crashed (500, not a clean validation error) the moment an editor
actually used the "linked code_node id" field -- a real, officially-supported
part of the disparity-loader feature. Verified empirically before the fix
(reproduced the 500 with a real UUID), then after.

**Fix:** retyped `code_node_id: UUID | None = None` in
`DemographicAnnotationCreate` (Pydantic natively parses a form string into a
`uuid.UUID`, and raises a clean `ValidationError` -- already caught -- on a
malformed one). `app/schemas.py`.

**Verification:** `tests/test_disparity_endpoints.py::test_create_annotation_with_real_code_node_id`
and `::test_create_annotation_with_malformed_code_node_id_is_422_not_500` (new).

### Finding 2 (real bug, fixed) -- invalid `decision` value crashed with HTTP 500

**Where:** both `app/routers/plain_language.py::submit_review` and
`app/routers/legal_status.py::submit_review` constructed a Pydantic action
model (`PlainLanguageReviewAction` / `CaseStatuteImpactReviewAction`) directly
inside the handler body, with no `try`/`except`. FastAPI only auto-converts
*its own* request-parsing validation errors into clean 422s -- a
`pydantic.ValidationError` raised by code the handler itself calls is an
unhandled exception, so an invalid `decision` value (anything other than the
legitimate choices) produced a raw 500.

**Impact:** not a safety-gate bypass -- confirmed empirically that the row's
guarded field is untouched when this happens, because the crash occurs before
any database write. It is a robustness/error-handling gap: a malformed
request (buggy client, manual curl, a future UI bug) gets an opaque 500
instead of a clear 422 telling the caller what was wrong.

**Fix:** two changes, belt-and-suspenders: (a) typed the `decision` Form
parameter itself as `Literal[...]` so FastAPI's own request validation
rejects a bad value before the handler body runs at all; (b) wrapped the
remaining `ActionModel(...)` construction in `try`/`except ValidationError`
that re-raises as `HTTPException(422, ...)`, in case any *other* field (not
just `decision`) fails validation later. `app/routers/plain_language.py`,
`app/routers/legal_status.py`.

**Verification:** `tests/test_gates.py::test_bogus_decision_value_is_422_and_leaves_state_unchanged` (new).

### Finding 3 (real gap, fixed) -- `reading_grade_level` was computed but never saved

**Where:** `app/routers/plain_language.py` computes `flesch_kincaid_grade(...)`
live on every page view and display, but never wrote the result back to
`PlainLanguageSummary.reading_grade_level` -- a column that exists in the
shared schema specifically to carry this score (`mvp-tech-spec.md` §4). Every
row's `reading_grade_level` stayed `NULL` forever, regardless of how many
times it was reviewed or approved.

**Impact:** apps/api (and anyone querying the table directly) would never see
a recorded reading-grade score for any summary this tool ever touched, even
an approved, published one.

**Fix:** persist `summary.reading_grade_level = flesch_kincaid_grade(action.summary_text)`
on every save (covers `save_edit`, `approve`, and `reject`, so the stored
score always reflects the text actually on the row). `app/routers/plain_language.py`.

**Verification:** `tests/test_gates.py::test_approve_persists_reading_grade_level` (new).

### Finding 4 (dead code / misleading docstring, fixed)

**Where:** `app/services/llm_drafting.py`'s module docstring claimed "these
functions exist here only so the review tool's seed data demonstrates the
instrumented call shape it expects to see in traces." This was false:
`seed/seed_data.py` constructs its demo `PlainLanguageSummary` /
`CaseStatuteImpact` rows directly via SQLAlchemy and never imports or calls
either function. The functions (and the `@traceable_llm_call` decorator they
demonstrate) were entirely untested and uncalled from anywhere in this
codebase.

**Fix:** corrected the docstring to describe what the module actually is (a
reference shape for `apps/ingestion/*` to copy, exercised by nothing here),
and added `tests/test_llm_drafting.py` so the module at least has smoke
coverage (imports cleanly, raises `NotImplementedError` as documented) rather
than zero.

### Finding 5 (dead code, fixed) -- unused imports and an unused type alias

- `app/schemas.py` imported `datetime.date` and `datetime.datetime`, neither
  used anywhere in the file (found via `pyflakes`).
- `app/schemas.py::IMPACT_TYPES` (a `Literal` of the four `impact_type`
  values) was defined but never referenced anywhere -- `impact_type` is not
  editable through this tool (it's set by the not-yet-built ingestion
  pipeline), so nothing validates against it.

**Fix:** removed both unused imports and the unused `IMPACT_TYPES` alias.
`pyflakes app seed tests` is clean after the fix.

### Finding 6 (design-system violation, fixed) -- a leftover hardcoded hex color

**Where:** `app/templates/disparity_form.html`'s validation-error panel used
`style="border-color:#9a1f1f;"` -- a raw hex left over from before the
design-system pass (the old ad-hoc "bad" red this app used before adopting
`docs/design-system.md`'s tokens), close to the reserved legal-status "struck
down" red the design doc says must never be reused outside the public badge
(§3.3).

**Fix:** replaced the inline style with a `.form-error` class in
`app/templates/base.html` using the same amber "needs attention" tokens
already established for the citation-match pill's ambiguous/unknown states,
consistent with the rest of the tool's palette discipline.

### Finding 7 (incomplete feature, fixed) -- the bulk disparity import had no UI and no test

**Where:** `POST /review/disparity/import` existed and worked in isolation,
but (a) no template linked to it or exposed a file-upload form, so an actual
editor using the tool through a browser had no way to reach it, and (b)
nothing tested it end-to-end -- `tests/test_disparity_validation.py` only
ever called `DemographicAnnotationCreate(...)` directly, never the real HTTP
route, which is exactly why Finding 1's `code_node_id` bug went unnoticed in
the first place for the single-entry form and would have gone equally
unnoticed here.

**Fix:** added a file-upload form to `app/templates/disparity_list.html`
posting to `/review/disparity/import`, and added
`tests/test_disparity_endpoints.py` covering: create without a
`code_node_id`, create with a real one, create with a malformed one (422,
not 500), a missing required field (422), a valid bulk YAML import (both
rows land), and a batch with one bad entry (the whole batch is rejected, zero
rows land -- confirming the "no partial import" guarantee the docstring
already claimed but nothing had tested).

### Finding 8 (dead CSS, fixed)

`app/templates/base.html` defined `form.inline { display: inline; }` and a
`--space-1: 4px` custom property, neither referenced by any template. Removed.

### Finding 9 (documented risk, not a code fix) -- CourtListener response-shape assumption is unverified

`app/services/courtlistener.py`'s parsing of the citation-lookup response
(`citations[].clusters[]` with `id` / `case_name` / `absolute_url`) was
written from documentation/memory of the API shape, not validated against a
live response (this environment has no network access to CourtListener and
no API key). This was already flagged as a known risk before this pass;
re-verified it's still unresolved and still worth flagging rather than
silently trusting. **No fix possible without live API access** -- recommend a
manual smoke test against a real `COURTLISTENER_API_KEY` before launch.

---

## 3. Codex cross-check -- blocked, not completed

The brief asked for an independent Codex pass (`codex exec`/`codex review`)
specifically hunting for gate-bypass risks, for inter-rater reliability.
Codex CLI is installed (`codex-cli 0.154.0`) and callable, but **every
invocation was refused by this session's own auto-mode permission
classifier** -- first under "Unsanctioned Communication" for a full prompt,
then under "Undermining Oversight" for a minimal read-only smoke test. Per
this session's standing instructions, a denied action is not something to
route around with a different flag or a smaller step, so I stopped there
rather than retrying further.

**This part of the ask is not done.** The manual audit in §1 above is
thorough (exhaustive grep-based inventory of every mutation site, not a
sample), but it is still one reviewer. If an independent Codex pass is still
wanted, it needs the user's explicit go-ahead for this session (or another
session/tool with that permission) to invoke it.

---

## 4. What was re-verified and found solid (no changes needed)

- `tests/test_schema_drift.py`'s `ast`-based column/enum comparison against
  `apps/api/app/models/*.py` still passes and still meaningfully catches
  drift (re-confirmed by re-running the sabotage-then-revert check from the
  commit that introduced it).
- The three queues' routes are all registered, all reachable, and (after
  Finding 7's fix) all have at least one test exercising the real HTTP route,
  not just a schema or service function in isolation.
- No SQL injection surface: every DB access goes through the SQLAlchemy ORM
  with bound parameters; YAML parsing uses `yaml.safe_load` (not the unsafe
  `yaml.load`); JSON parsing uses the standard library.
- `app/templates/`'s design-system compliance (pills, buttons, palette) from
  the previous session's pass holds up under this re-read, aside from
  Finding 6's one leftover inline style.

## 5. Net test count

Before this pass: 25 passing (`test_disparity_validation`,
`test_flesch_kincaid`, `test_gates`, `test_schema_drift`).
After: **35 passing** -- added `test_disparity_endpoints.py` (6 tests),
`test_llm_drafting.py` (2 tests), and 2 new tests inside `test_gates.py`.
