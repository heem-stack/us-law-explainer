# Design System — US Law Explainer

This document is the visual and UX contract for the US Law Explainer. It is binding for `apps/web` and for any UI surface in `apps/review`. It translates the product's two non-negotiable constraints — **this is a trust-critical civic reference tool, not a consumer app or an AI product** (per `docs/mvp-tech-spec.md` §9) and **fact and characterization must never visually blend** (per `docs/research-report.md`, "Fact and characterization must be visibly different things," and `mvp-tech-spec.md` §6, §9) — into concrete, implementable rules: hex values, a type scale, spacing units, component states, and the exact layout for the three-panel statute view.

Nothing here is decorative guesswork. Every color pair below is contrast-checked against WCAG 2.2 AA (≥4.5:1 normal text, ≥3:1 large text/UI components); the math is shown so it can be re-verified instead of trusted on faith.

---

## 1. Tone and feel

The product is closer to a well-run government record system or a law-library reading room than to a SaaS dashboard or a marketing site. The visitor should feel: *this is accurate, this is sourced, nobody is trying to sell me anything, nobody is pretending to be my friend.*

Concretely, that means:

- **Restraint over expression.** Clear hierarchy, generous whitespace, and a near-monochrome palette with one functional accent color — not brand personality, not "delight."
- **Structure over cleverness.** Legal citation conventions (title/chapter/section, "§", italicized case names) are *kept*, not simplified away — the plain-language summary sits alongside the citation, never replaces it.
- **Density that respects the reader.** A 4th-grader and a public defender both use this site; the plain-language layer serves the former without infantilizing the latter, and the legal-citation layer serves the latter without intimidating the former. They coexist on the same page, visually distinct (see §5).
- **Quiet confidence, not reassurance-by-decoration.** No badges-as-trust-signals, no "verified by AI" shields, no progress-bar gamification. Trust is earned by sourcing and clarity, not by visual trust theater.
- **Government/legal-reference register:** think Cornell LII, GovInfo.gov, CourtListener, or a well-designed state legislature site — not Stripe, not Notion, not a chat product.

---

## 2. Hard constraints (non-negotiable)

These are product rules, not style preferences. Any PR that violates them should be rejected in review regardless of how polished it otherwise looks.

1. **No AI-chatbot visual language, anywhere in the UI.**
   - No sparkle (✨) or magic-wand icons, on any button, badge, loading state, or feature callout.
   - No gradient "AI glow," animated shimmer, or iridescent/holographic treatment on any element.
   - No chat-bubble metaphors for displaying the plain-language summary, search results, or anything else — it is reference content in a document pane, never a conversational turn.
   - No "assistant," "AI," "ask," or first-person-AI framing in UI copy, button labels, or empty states (e.g., never "Ask the assistant" — use "Search" or "Browse by topic"). AI is used in the back-office review pipeline; it is invisible to the end user by design, per `mvp-tech-spec.md` §6.
2. **No emojis anywhere in the UI** — not in icons, not in labels, not in body copy, not in empty/error states, not in the admin/review tooling.
3. **The plain-language summary, the legal-status badge, and the disparity panel are three structurally separate UI regions.** They may never be merged into one visual block, one score, one color-coded "rating," or one sentence. See §6 for the enforced layout.
4. **Every disparity-panel finding renders its source, year, and population-studied caption inline, in the same visual unit as the finding** — never as a tooltip, footnote, or separate page the reader must navigate to.

---

## 3. Color palette

One neutral scale, one functional accent (used only for interactive elements, per the 60/30/10 and "accent = clickable" conventions), and three status colors reserved exclusively for the legal-status badge. No other hues are introduced anywhere in the product.

### 3.1 Neutrals (ink, surface, border)

| Token | Hex | Use |
|---|---|---|
| `ink-900` | `#14213D` | Headings, primary navigation text |
| `ink-700` | `#3A3F4B` | Body copy, statute text, UI labels |
| `ink-500` | `#6B7280` | Secondary/meta text (timestamps, byline-style source attribution) |
| `ink-400` | `#9CA3AF` | Placeholder text, disabled text |
| `surface-0` | `#FFFFFF` | Page background, card background |
| `surface-1` | `#F6F7F9` | Page canvas behind cards (subtle layering, per visual-craft depth guidance) |
| `surface-2` | `#EDEFF3` | Hover/pressed surface for neutral controls |
| `border-subtle` | `#E2E4E9` | Card borders, dividers, input borders (default) |
| `border-strong` | `#C7CBD3` | Input borders (focus-adjacent, not focus itself), table rules |

### 3.2 Accent (interactive only)

| Token | Hex | Use |
|---|---|---|
| `accent-600` | `#1D4ED8` | Links, primary button fill, active nav indicator, focus ring core |
| `accent-700` | `#1E40AF` | Hover/pressed state for accent-600 |
| `accent-100` | `#E8EEFC` | Accent-tinted background (selected state, active tab underline backing) |

This blue is used **only** where something is clickable or currently selected — it never appears as decoration, a section background, or a data-visualization color (disparity-panel charts get their own neutral treatment, §6.4).

### 3.3 Legal-status colors (reserved — badge only)

These three colors are used **nowhere else in the product**. Reusing them for anything unrelated to the legal-status badge (e.g., a generic "success" toast) breaks the signal they carry.

| Status | Text | Background fill | Border |
|---|---|---|---|
| **Active** | `#15803D` (`status-active-text`) | `#EAF7EE` (`status-active-bg`) | `#BBE3C8` |
| **Repealed / Superseded** | `#52525B` (`status-repealed-text`) | `#F1F1F3` (`status-repealed-bg`) | `#D4D4D8` |
| **Struck down by court** | `#B91C1C` (`status-struck-text`) | `#FDECEC` (`status-struck-bg`) | `#F3C6C6`|

Status is also always carried by an icon and a text word, never by color alone (hard accessibility rule, §7).

### 3.4 Contrast verification (WCAG 2.2 AA)

Calculated via the standard relative-luminance formula, not estimated:

| Pair | Ratio | AA normal text (≥4.5:1) | AA large text/UI (≥3:1) |
|---|---|---|---|
| `ink-900` on `surface-0` | **15.98:1** | ✅ | ✅ |
| `ink-700` on `surface-0` | **10.53:1** | ✅ | ✅ |
| `accent-600` on `surface-0` (links, button text reversed) | **6.70:1** | ✅ | ✅ |
| White text on `accent-600` fill (primary button) | **6.70:1** | ✅ | ✅ |
| `status-active-text` on `surface-0` / `status-active-bg` | **5.01:1** | ✅ | ✅ |
| `status-repealed-text` on `surface-0` / `status-repealed-bg` | **7.75:1** | ✅ | ✅ |
| `status-struck-text` on `surface-0` / `status-struck-bg` | **6.47:1** | ✅ | ✅ |

`ink-500` (`#6B7280`) is **not** used for body text — only for meta/caption text set at 13px+ where its ~4.6:1 ratio on white still clears AA, and never for anything load-bearing (citations, summaries, findings).

---

## 4. Typography

Two type families, used for two distinct reading modes — this is a functional distinction (approachable vs. authoritative), not decoration, per the brief's own framing.

- **UI and plain-language family — Inter** (system fallback: `-apple-system, Segoe UI, Roboto, sans-serif`). Used for all navigation, controls, the plain-language summary, search, and the disparity panel. Humanist, screen-optimized, reads as modern-and-clear rather than formal.
- **Legal-text family — Source Serif 4** (fallback: `Georgia, "Times New Roman", serif`). Used only for the verbatim statute/regulation text block and formal legal citations (e.g., `18 U.S.C. § 1001`, case names). Serif carries the "this is the actual, authoritative text" signal per editorial/legal convention — never used for UI chrome.

Max two families, as above; weight does the rest of the work (semibold/bold for hierarchy, regular for reading).

### 4.1 Type scale

| Token | Size / line-height | Weight | Family | Use |
|---|---|---|---|---|
| `display` | 32px / 40px | 700 | Inter | Page-level title (statute citation heading, search results page title) |
| `h2` | 24px / 32px | 700 | Inter | Section headings (e.g., "Plain-Language Summary," "Legal Status," "Enforcement Disparities") |
| `h3` | 20px / 28px | 600 | Inter | Card/subsection headings |
| `h4` | 16px / 24px | 600 | Inter | Field labels, grouped-list headers |
| `body` | 16px / 24px | 400 | Inter | UI copy, nav, form text, disparity-panel prose |
| `summary` | 18px / 29px (1.6×) | 400 | Inter | **Plain-language summary text specifically** — one step larger and looser than body for the 4th–6th-grade reading target; measure constrained to 60–75 characters |
| `statute` | 17px / 27px (1.6×) | 400 | Source Serif 4 | **Verbatim statute/citation text specifically** — serif, measure constrained to 60–70 characters, slightly tighter than summary to read as "document," not "prose" |
| `meta` | 13px / 18px | 500 | Inter | Source attribution, dates, population-studied captions, timestamps |
| `micro` | 12px / 16px | 600, uppercase, 0.02em tracking | Inter | Badge labels, eyebrow labels, table column headers |

Rules carried from the UX skill's numeric defaults: never below 12px for any UI text; line-height 1.5–1.6× for all body-weight text; headings get weight + size + `ink-900`, body gets `ink-700` — darker always means "more important," never the reverse. Numerals in citations and dates are tabular/lining, never styled.

### 4.2 Why `summary` and `statute` differ

The plain-language summary must feel *approachable*: larger text, looser leading, sans-serif, slightly wider measure — optimized for a reader who may be encountering legal content for the first time, at a 4th–6th-grade Flesch-Kincaid target per `mvp-tech-spec.md` §1.3. The verbatim statute text must feel *precise and authoritative*: serif, tighter measure, slightly smaller — it signals "this is the primary source, handle with care," consistent with how legal publishers (Cornell LII, GovInfo) typeset actual code text. The two should never be set in the same type scale on the same page; a reader should be able to tell which one they're reading without looking at the heading.

---

## 5. The three-panel statute view (hard layout requirement)

This is the single most important layout in the product. It implements the MVP's hardest rule verbatim: **the legal-status badge (court-sourced fact) and the disparity panel (dataset-sourced characterization) must never visually or structurally blend into one score, one badge, or one claim** (`mvp-tech-spec.md` §9; `research-report.md`, "Fact and characterization...").

### 5.1 Structure

A statute detail page is **three distinct, independently-bordered panels**, stacked vertically on mobile and arranged as below on desktop (≥1024px):

```
┌─────────────────────────────────────────────────────────┐
│  Citation header (statute text family, h2)                │
│  "18 U.S.C. § 1001 — False statements"                    │
│  [ Legal-status badge — inline, top-right of header ]     │
└─────────────────────────────────────────────────────────┘

┌───────────────────────────┐   ┌───────────────────────────┐
│  PANEL A                    │   │  PANEL B                    │
│  Plain-Language Summary     │   │  Verbatim Statute Text      │
│  (surface-0 card,           │   │  (surface-1 card,           │
│   summary type, h2 label    │   │   statute type, h2 label    │
│   "Plain-Language Summary") │   │   "Statute Text")           │
└───────────────────────────┘   └───────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│  PANEL C — Enforcement Disparities                         │
│  (full-width, visually separated by a 32px gap + a         │
│   1px border + a distinct h2 label "Documented               │
│   Enforcement Disparities," never touching Panel A/B)      │
│                                                             │
│  Each finding: source name · year · population studied,     │
│  always rendered inline with the finding, same card.        │
└─────────────────────────────────────────────────────────┘
```

### 5.2 Enforced separation rules

- **Minimum 32px of whitespace** between Panel A/B and Panel C — never a shared border, never a shared background tint. This is deliberately *more* than the gap between Panel A and Panel B, because A/B are both "about the law itself" while C is categorically different (a statistical/editorial characterization).
- **Panel C gets its own background tint** (`surface-1`, `#F6F7F9`) distinct from Panel A/B's `surface-0` white — a visitor should be able to tell, from a blurred screenshot, that Panel C is a different kind of content.
- **The legal-status badge lives only in the citation header, never inside Panel C.** A disparity finding is never allowed to carry, reference, or visually echo the badge's color (green/gray/red) — disparity findings use neutral `ink-700` text only, with no status-colored chips, to prevent a reader from conflating "struck down" (court fact) with "disproportionate impact" (statistical finding).
- **Panel C's heading is always "Documented Enforcement Disparities," never "Fairness Score," "Bias Rating," or any single-number framing.** No composite score, gauge, or star rating is ever rendered for Panel C — each finding stands on its own with its own source citation, per `mvp-tech-spec.md` §6.3's hard rule against AI-generated or conflated disparity claims.
- **Every Panel C finding is its own sub-card** inside the panel (not a bare list item) so that `source_name` / `source_year` / `population_studied` render as a visually bound caption underneath the finding text — same card, `meta` type, never a tooltip or footnote (Hard Constraint §2.4).

### 5.3 Mobile (< 768px)

Stack order: citation header → legal-status badge (inline under citation, not floating) → Panel A (Plain-Language Summary) → Panel B (Statute Text, collapsed under a "View full statute text" disclosure by default, since the plain-language summary is the primary reading path on small screens) → Panel C, with the same 32px-minimum gap and distinct `surface-1` tint preserved.

---

## 6. Component guidance

### 6.1 Buttons

One scheme, reused everywhere — never recolored per context.

| Variant | Fill | Text | Border | Use |
|---|---|---|---|---|
| Primary | `accent-600`, hover `accent-700` | white | none | One per screen/section — the single most important action (e.g., "Search") |
| Secondary | `surface-0` | `ink-900` | 1px `border-strong` | Supporting actions (e.g., "View full statute text") |
| Tertiary / text | transparent | `accent-600` | none, underline on hover | Low-emphasis actions (e.g., "See version history") |
| Destructive (review tooling only — e.g., "Reject AI candidate") | `surface-0` | `status-struck-text` | 1px `#F3C6C6` | Never filled solid red; a reject action should look serious, not alarming |

States required for every variant: **default, hover, focus-visible, pressed, disabled.** Disabled = 40% opacity + `cursor: not-allowed`, never removed from layout. Focus-visible uses the shared focus ring (§7.2) regardless of variant.

Corner radius: **6px** on all buttons, inputs, and cards — one radius value for the whole product, no exceptions (consistency rule: uniform shape language).

### 6.2 Legal-status badge

A pill, not a dot-and-label free-floating pair: icon + text in one bordered container, so the status is legible even in grayscale printouts or screen-reader-only contexts (icon has `aria-hidden`, text is the accessible name).

```
[ ✓  Active ]                 — status-active-*
[ ⊘  Repealed ]                — status-repealed-* (icon: slash/strike glyph, not an emoji)
[ ⚠  Struck down — see case ]  — status-struck-*, with inline link to the citation
```

- Fixed height 28px, horizontal padding 10px, `micro` type (12px, 600 weight, uppercase), 6px corner radius, 1px border in the status's border color.
- Icon set: simple geometric outline glyphs (check, slash, triangle) from a single icon library (e.g., Lucide/Heroicons outline) — never emoji, never filled "badge" ribbons, never a shield (shield iconography reads as "verified/trust," which overclaims what a court record is).
- "Struck down" always links to the case citation inline — the badge is never a dead end.

### 6.3 Cards

- `surface-0` background, 1px `border-subtle`, 6px radius, `soft` shadow tier only (`0 4px 12px rgba(20,33,61,0.06)` — tinted toward `ink-900`, never pure black, per shadow-tinting guidance). No `medium`/`strong` shadow tiers on static content cards — reserve those for modals and dropdowns (§6.6).
- Internal padding: 24px on desktop, 16px on mobile (4px-multiple spacing system throughout — no odd values).
- Cards never carry a colored left-border "accent stripe" — that pattern reads as dashboard/SaaS, not reference document.

### 6.4 Disparity-panel data display

- Findings render as **text + sourced caption**, not charts, by default (the underlying data is curated prose findings, per `mvp-tech-spec.md`'s `demographic_impact_annotation` schema — not a time series). If a future chart is added (e.g., a state-comparison map), it uses the neutral palette only (`ink` scale + `accent-600` for the single highlighted item) — never a red/green "good/bad" gradient, which would reintroduce the fact/characterization conflation this whole panel exists to avoid.
- Caption format, every time, no exceptions: `Source Name, Year · Population studied: [text]` in `meta` type, directly under the finding.

### 6.5 Search bar

- Single input, full width of its container, 44px height (comfortable touch target), 6px radius, placeholder in `ink-400`: `"Ask a question, or search a citation (e.g., 18 U.S.C. § 1001)"` — the placeholder itself teaches the two supported query styles.
- No autosuggest dropdown styled as a chat/AI completion list — autosuggest results render as a plain bordered list matching search-results-page styling (citation + short snippet), not as "suggestions from the assistant."
- Search icon is a plain magnifying glass, left-aligned inside the input; no sparkle, no "ask AI" icon ever appears in or near this field.

### 6.6 Jurisdiction picker / map

- Default view is a **plain list** grouped by level (Federal, then states alphabetically, then DC) — the map is a secondary, optional visualization, not the only way to navigate, so the picker remains fully usable without any graphical map rendering (critical for low-end devices and screen readers, per the IA-simplicity goal in §8).
- Map fill colors: unselected states use `surface-2`; hover uses `accent-100`; selected/active state uses `accent-600` outline + `accent-100` fill. No choropleth color-by-metric on this picker — that visual language is reserved exclusively for the (separate, clearly labeled) disparity-comparison views, never for plain navigation.
- County/city clicks resolve to the "not covered by this platform" stub card (per `mvp-tech-spec.md` §1.2) — same card styling as everything else, `surface-1` background, a plain outbound link to the relevant Municode/American Legal Publishing page, and a visible one-line disclaimer in `meta` type: "Local laws aren't covered yet — this link leaves the platform and isn't verified by it."

### 6.7 Review-tooling components (internal only — `apps/review`)

These are never shown to end users; they exist so a human editor can triage AI-drafted candidates before anything publishes (per `mvp-tech-spec.md` §6). Because an editor may have the public site open in one tab and the review tool in another, **these components use their own hex values, never the legal-status badge's reserved colors (§3.3)** — a screenshot of either surface should never be mistaken for the other.

**Citation-match state** (does the cited case actually resolve against CourtListener?) — a pill, same shape/sizing as the public badge (§6.2) but with distinct colors so it reads as "internal work item," not "public fact":

| State | Text | Background | Icon |
|---|---|---|---|
| Citation found | `accent-600` `#1D4ED8` | `accent-100` `#E8EEFC` | check-outline |
| Not found | `ink-700` `#3A3F4B` | `surface-2` `#EDEFF3` | question-outline (neutral — "not found" is a work item, not a failure) |
| Ambiguous (multiple matches) | `#92400E` (`review-amber-text`) | `#FDF3E7` (`review-amber-bg`) | alert-outline |
| Unknown (lookup not configured / lookup error) | `#92400E` (`review-amber-text`) | `#FDF3E7` (`review-amber-bg`) | alert-outline — same amber as Ambiguous: both need editor attention before the candidate can move forward |

**Candidate review state** (`ai_candidate` / `human_verified` / `rejected` from `case_statute_impact.verification_status`):

| State | Text | Background | Notes |
|---|---|---|---|
| Needs review (`ai_candidate`) | `ink-500` `#6B7280` | `surface-2` `#EDEFF3` | Default state for anything not yet actioned |
| Verified (`human_verified`) | `accent-700` `#1E40AF` | `accent-100` `#E8EEFC` | Accent, not `status-active` green — this is an internal editorial action, not the public "Active" legal status |
| Rejected | `ink-700` `#3A3F4B` text, outline only | `surface-0` white | Same outline-not-filled treatment as the destructive button (§6.1) — a rejection should look deliberate, not alarming |

**Model confidence display** — render as a plain text label, never a numeric score or percentage bar (false precision invites over-trust in exactly the way `mvp-tech-spec.md` §6.2 warns against for LLM legal-claim candidates):

| Label | Text | Background |
|---|---|---|
| High confidence | `accent-600` `#1D4ED8` | `accent-100` `#E8EEFC` |
| Medium confidence | `#92400E` | `#FDF3E7` |
| Low confidence | `ink-500` `#6B7280` | `surface-2` `#EDEFF3` |

Confidence and citation-match pills sit next to each other in the review queue row, each independently labeled — never combined into one composite indicator, for the same reason the public-facing badge and disparity panel never combine (§5.2): a reviewer must be able to see "citation resolves" and "model is confident" as two separate, individually falsifiable signals, not one blended trust score.

---

## 7. Accessibility specifics

Baseline: **WCAG 2.2 AA**, verified, not assumed (§3.4 shows the math). Beyond the minimum floor:

### 7.1 Contrast

- Normal text ≥ 4.5:1 (all pairs in §3.4 clear this).
- Large text (≥24px regular or ≥19px bold) and UI components/icons ≥ 3:1.
- Status is never color-only: every badge state pairs a distinct icon shape **and** a text word with its color (§6.2).

### 7.2 Focus states

- One focus treatment, used everywhere, no per-component variation: a **2px solid `accent-600` outline, offset 2px from the element edge** (`outline-offset: 2px`), visible against both `surface-0` and `surface-1` backgrounds. Never remove `:focus` styling; never rely on `:focus-visible` alone without a fallback for browsers that don't support it.
- Tab order follows visual/reading order exactly: citation header → badge → Panel A → Panel B → Panel C, never jumping around the three-panel layout.
- All interactive elements (including the reading-level toggle and read-aloud button, §7.3) are reachable and operable by keyboard alone — verified by a keyboard-only pass before any surface ships, per the UX skill's accessibility checklist.

### 7.3 Reading-level toggle and read-aloud button

- **Placement:** both controls live in a persistent, small **utility row directly above Panel A** (Plain-Language Summary) — not floating, not in a hamburger menu, not in the global header. They are scoped visually to the content they affect.
- **Reading-level toggle:** a simple two-state segmented control, text-labeled `Standard` / `Simple`, not icon-only, not a slider (a slider implies a continuous scale the underlying content doesn't actually support — there are exactly two reviewed reading levels available). Selected state uses `accent-100` fill + `accent-600` text, matching the shared selected-state treatment used elsewhere (consistency rule).
- **Before a second reviewed reading level exists in the data** (i.e., `plain_language_summary` has only one human-reviewed text per statute version): **do not render the toggle at all** — not as a disabled control, not as a static "Standard" label. A control-shaped element with nothing to switch to reads as broken regardless of intent (confirmed by user-facing QA), and a static label earns no place either (§8: "every element must earn its place") — it occupies the segmented control's slot while doing nothing a reader needs. The utility row simply shows only the read-aloud button until both levels are real. Reintroduce the full two-option control, wired to two independently reviewed strings, the moment a second level exists — this is a data-availability gate, not a redesign.
- **Read-aloud button:** plain outline speaker icon + the text label "Listen," secondary-button styling (§6.1), placed to the right of the reading-level toggle in the same row. On activation, it becomes a "Pause" button with a filled pause icon — no waveform animation, no AI-voice branding, no sparkle. It reads only Panel A's current text (whichever reading level is selected) — it is scoped to the plain-language summary, not the verbatim statute text, since read-aloud over dense legal citation text is a separate, lower-priority need not in MVP scope.
- Both controls carry explicit `aria-label`s (`"Switch to simple reading level"`, `"Read summary aloud"`) independent of their visible text, since icon-adjacent labels alone are insufficient for screen-reader users navigating by role.

### 7.4 Structure and content

- Heading hierarchy is strict and non-skipping on every page (`h1` page title → `h2` panel labels → `h3`/`h4` within panels) — never skip a level for visual-size reasons; use type-scale overrides instead of heading-level hacks.
- Every outbound link (case citations, Municode/American Legal links, dataset source URLs) is visually distinct (underline + `accent-600`, not color alone) and its link text names the destination ("read the full opinion in *Lawrence v. Texas*," not "click here").
- Alt text is required on every icon that carries meaning (badge icons get accessible text via the badge's text label, not duplicated alt text — avoid redundant announcement).

---

## 8. What "easy to use" means here, concretely

This is an information-architecture and interaction commitment, not a vibe:

1. **Three entry points, no more, on the homepage:** search bar, jurisdiction browser (federal + state list/map), and a plain-language topic list (voting, school, work, family, police — per `research-report.md`'s own framing of how a fourth grader should be able to use this). No fourth "feature" competes for homepage attention.
2. **Plain navigation labels, never clever ones.** "Search," "Browse by State," "Browse by Topic," "Statute Text," "Plain-Language Summary," "Legal Status," "Enforcement Disparities" — every label says exactly what it is. No "Explore," no "Discover," no "Insights."
3. **One primary action per screen.** The search results page's primary action is "open a result"; a statute page has no competing primary action (the reading-level toggle and read-aloud button are explicitly secondary, styled accordingly in §6.1/§7.3).
4. **Minimum choices per screen.** The jurisdiction picker defaults to a flat list, not a multi-step wizard; the reading-level toggle is binary, not a slider with many steps (§7.3); search has exactly one input, no advanced-search panel exposed by default.
5. **No feature requires understanding the product's internals to use.** A reader never needs to know what "human-reviewed" or "verification_status" means — those are review-pipeline mechanics (`mvp-tech-spec.md` §6); the UI's only observable promise is that what's shown has already cleared that bar. The UI never exposes an "unreviewed" or "draft" state to end users at all, because unreviewed content is never served to them in the first place.
6. **Everyday phrasing works, legal phrasing also works.** The search placeholder (§6.5) is the single clearest expression of this: both "can police search my car" and "18 U.S.C. § 1001" are valid, equally first-class queries — the UI never signals that one query style is the "real" way to use the tool.

---

## 9. Summary table for implementers

| Decision | Value |
|---|---|
| UI/summary font | Inter |
| Legal-text font | Source Serif 4 |
| Base body size | 16px / 24px line-height |
| Plain-language summary size | 18px / 29px line-height |
| Statute text size | 17px / 27px line-height |
| Spacing unit | 4px multiples (4/8/16/24/32) |
| Corner radius (global) | 6px |
| Primary accent | `#1D4ED8` |
| Panel A/B ↔ Panel C gap | ≥32px, distinct background tint |
| Focus ring | 2px solid `#1D4ED8`, 2px offset |
| Contrast floor | WCAG 2.2 AA (4.5:1 text / 3:1 UI) |
| AI-chatbot visual language | Banned outright (§2.1) |
| Emojis | Banned outright (§2.2) |
