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
- **Independent, and says so.** The site looks as sober as an official reference but never passes for one. No seals, eagles, flags or "official site" banners, and every page says it is not a government website.
- **Flat pages, not cards.** Sections are separated by space and thin rules. Boxes, shadows, large corner radii, small labels above headings, side stripes and icon tiles are the generic look this design avoids.
- **Government/legal-reference register:** think Cornell LII, GovInfo.gov, CourtListener, or a well-designed state legislature site — not Stripe, not Notion, not a chat product.

---

## 2. Hard constraints (non-negotiable)

These are product rules, not style preferences. Any PR that violates them should be rejected in review regardless of how polished it otherwise looks.

1. **No AI-chatbot visual language, anywhere in the UI.**
   - No sparkle (✨) or magic-wand icons, on any button, badge, loading state, or feature callout.
   - No gradient "AI glow," animated shimmer, or iridescent/holographic treatment on any element.
   - No chat-bubble metaphors for displaying the plain-language summary, search results, or anything else — it is reference content in a document pane, never a conversational turn.
   - No "assistant," "AI," "ask," or first-person-AI framing in UI copy, button labels, or empty states (e.g., never "Ask the assistant" — use "Search" or "Browse by topic"). AI is used in the back-office review pipeline and never shown as a feature. The one place that names it is the terms of use, which say that some summaries start as an AI draft; hiding that would mislead readers.
2. **No emojis anywhere in the UI** — not in icons, not in labels, not in body copy, not in empty/error states, not in the admin/review tooling.
3. **The plain-language summary, the legal-status badge, and the disparity panel are three structurally separate UI regions.** They may never be merged into one visual block, one score, one color-coded "rating," or one sentence. See §6 for the enforced layout.
4. **Every disparity-panel finding renders its source, year, and population-studied caption inline, in the same visual unit as the finding** — never as a tooltip, footnote, or separate page the reader must navigate to.

---

## 3. Color palette

One neutral scale, one functional accent (used only for interactive elements, per the 60/30/10 and "accent = clickable" conventions), and three status colors reserved exclusively for the legal-status badge. No other hues are introduced anywhere in the product.

### 3.1 Neutrals (ink, surface, border)

| Token | Hex | Use |
|---|---|---|
| `ink-900` | `#13233F` | Headings, primary navigation text |
| `ink-700` | `#2F3747` | Body copy, statute text, UI labels |
| `ink-500` | `#566073` | Secondary/meta text (timestamps, byline-style source attribution) |
| `ink-400` | `#6B7485` | Placeholder text, disabled text |
| `surface-0` | `#FFFFFF` | Page background |
| `surface-1` | `#F3F5F8` | Search band, footer, the notice above the header, and the disparity panel |
| `surface-2` | `#E7EBF1` | Hover/pressed surface for neutral controls |
| `border-subtle` | `#D9DEE6` | Rules between sections and rows |
| `border-strong` | `#838D9F` | Borders of inputs and secondary buttons (at least 3:1 on white) |

### 3.2 Accent (interactive only)

| Token | Hex | Use |
|---|---|---|
| `accent-600` | `#1B4F8F` | Links, primary button fill, active nav indicator, focus ring core |
| `accent-700` | `#143C6E` | Hover/pressed state for accent-600 |
| `accent-100` | `#E6EEF7` | Accent-tinted background (selected state, active tab underline backing) |

This blue is used **only** where something is clickable or currently selected — it never appears as decoration, a section background, or a data-visualization color (disparity-panel charts get their own neutral treatment, §6.4).

The header and the home page's search band are filled with `ink-900`. Text on them is white or `on-navy` (`#C9D5E6`), and the focus ring there is white.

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
| `ink-900` on `surface-0`, and white on `ink-900` | **15.67:1** | ✅ | ✅ |
| `ink-700` on `surface-0` | **11.94:1** | ✅ | ✅ |
| `ink-500` on `surface-1` | **5.80:1** | ✅ | ✅ |
| `accent-600` on `surface-0`, and white on `accent-600` | **8.20:1** | ✅ | ✅ |
| `accent-600` on `surface-1` | **7.51:1** | ✅ | ✅ |
| `on-navy` on `ink-900` | **10.56:1** | ✅ | ✅ |
| `border-strong` on `surface-0` | **3.35:1** | not used for text | ✅ |
| `status-active-text` on `status-active-bg` | **4.55:1** | ✅ | ✅ |
| `status-repealed-text` on `status-repealed-bg` | **6.85:1** | ✅ | ✅ |
| `status-struck-text` on `status-struck-bg` | **5.66:1** | ✅ | ✅ |

`ink-500` is for secondary lines only: citations under a result, reading level, search hint.

---

## 4. Typography

Two type families, used for two distinct reading modes — this is a functional distinction (approachable vs. authoritative), not decoration, per the brief's own framing.

- **UI and plain-language family: Public Sans** (fallback: the system sans-serif). Used for navigation, controls, the plain-language summary, search and the disparity panel. It was drawn for U.S. public-service websites, so it reads as civic and plain.
- **Legal-text family — Source Serif 4** (fallback: `Georgia, "Times New Roman", serif`). Used only for the verbatim statute/regulation text block and formal legal citations (e.g., `18 U.S.C. § 1001`), a law's own title, and the site's name in the header. Serif carries the "this is the actual, authoritative text" signal per editorial/legal convention — never used for other UI text.

Max two families, as above; weight does the rest of the work (semibold/bold for hierarchy, regular for reading).

### 4.1 Type scale

| Name | Size / line-height | Weight | Family | Use |
|---|---|---|---|---|
| Home title | 44px / 52px (phone 32/38) | 700 | Public Sans | Home page only |
| `title-page` | 36px / 44px (phone 28/34) | 700 | Public Sans | Page titles |
| Law title | 40px / 48px (phone 30/38) | 700 | Source Serif 4 | The heading of a law |
| `title-section` | 22px / 28px | 700 | Public Sans | Sections of a page |
| Row title | 17 to 20px | 500 to 600 | Public Sans | Results, topics, places |
| Lead | 18px / 28px | 400 | Public Sans | The sentence under a page title |
| Body | 16px / 24px | 400 | Public Sans | Everything else |
| Summary | 19px / 31px | 400 | Public Sans | **Plain-language summary text**, at most 62ch |
| Statute | 18px / 30px | 400 | Source Serif 4 | **The law's own words**, at most 62ch |
| Small | 14 to 15px | 400 to 600 | Public Sans | Source details, footer, hints |

Headings are in sentence case. Nothing is set in capitals.

Rules carried from the UX skill's numeric defaults: never below 12px for any UI text; line-height 1.5–1.6× for all body-weight text; headings get weight + size + `ink-900`, body gets `ink-700` — darker always means "more important," never the reverse. Numerals in citations and dates are tabular/lining, never styled.

### 4.2 Why `summary` and `statute` differ

The plain-language summary must feel *approachable*: larger text, looser leading, sans-serif, slightly wider measure — optimized for a reader who may be encountering legal content for the first time, at a 4th–6th-grade Flesch-Kincaid target per `mvp-tech-spec.md` §1.3. The verbatim statute text must feel *precise and authoritative*: serif, tighter measure, slightly smaller — it signals "this is the primary source, handle with care," consistent with how legal publishers (Cornell LII, GovInfo) typeset actual code text. The two should never be set in the same type scale on the same page; a reader should be able to tell which one they're reading without looking at the heading.

---

## 5. The three-panel statute view (hard layout requirement)

This is the single most important layout in the product. It implements the MVP's hardest rule verbatim: **the legal-status badge (court-sourced fact) and the disparity panel (dataset-sourced characterization) must never visually or structurally blend into one score, one badge, or one claim** (`mvp-tech-spec.md` §9; `research-report.md`, "Fact and characterization...").

### 5.1 Structure

The parts of a law's page are separated by rules, not boxes, and come in this order:

1. **Header:** the law's title, then citation, place and date, then the legal-status badge with "See the source" and "Copy citation and link". A 2px `ink-900` rule closes it.
2. **Panel A, plain-language summary**, with the Listen button beside its heading.
3. **Panel B, statute text**, in the serif face.
4. **Where this text comes from.** Beside A and B from 1024px, and directly after B on smaller screens.
5. **Court rulings, what's inside, related laws, versions we have.**
6. **Panel C, documented enforcement disparities:** full width, on its own `surface-1` ground, at least 32px below everything else.

A and B are stacked, not side by side: a long law in half a page is hard to read, and the summary is the way in to it.

### 5.2 Enforced separation rules

- **Minimum 32px of whitespace** between Panel A/B and Panel C — never a shared border, never a shared background tint. This is deliberately *more* than the gap between Panel A and Panel B, because A/B are both "about the law itself" while C is categorically different (a statistical/editorial characterization).
- **Panel C gets its own background tint** (`surface-1`, `#F3F5F8`) distinct from Panel A/B's `surface-0` white — a visitor should be able to tell, from a blurred screenshot, that Panel C is a different kind of content.
- **The legal-status badge lives only in the citation header, never inside Panel C.** A disparity finding is never allowed to carry, reference, or visually echo the badge's color (green/gray/red) — disparity findings use neutral `ink-700` text only, with no status-colored chips, to prevent a reader from conflating "struck down" (court fact) with "disproportionate impact" (statistical finding).
- **Panel C's heading is always "Documented Enforcement Disparities," never "Fairness Score," "Bias Rating," or any single-number framing.** No composite score, gauge, or star rating is ever rendered for Panel C — each finding stands on its own with its own source citation, per `mvp-tech-spec.md` §6.3's hard rule against AI-generated or conflated disparity claims.
- **Every Panel C finding is its own entry** inside the panel, set off by a rule, so that `source_name` / `source_year` / `population_studied` render as a visually bound caption underneath the finding text, in the same entry, never a tooltip or footnote (Hard Constraint §2.4).

### 5.3 Mobile (< 768px)

Stack order: citation header → legal-status badge (inline under citation, not floating) → Panel A (Plain-Language Summary) → Panel B (Statute Text, collapsed under a "View the full text of the law" disclosure by default, since the plain-language summary is the primary reading path on small screens) → Panel C, with the same 32px-minimum gap and distinct `surface-1` tint preserved.

---

## 6. Component guidance

### 6.1 Buttons

One scheme, reused everywhere — never recolored per context.

| Variant | Fill | Text | Border | Use |
|---|---|---|---|---|
| Primary | `accent-600`, hover `accent-700` | white | none | One per screen/section — the single most important action (e.g., "Search") |
| Secondary | `surface-0` | `ink-900` | 1px `border-strong` | Supporting actions (e.g., "View the full text of the law") |
| Tertiary / text | transparent | `accent-600` | none, underline on hover | Low-emphasis actions (e.g., "See version history") |
| Destructive (review tooling only — e.g., "Reject AI candidate") | `surface-0` | `status-struck-text` | 1px `#F3C6C6` | Never filled solid red; a reject action should look serious, not alarming |

States required for every variant: **default, hover, focus-visible, pressed, disabled.** Disabled = 40% opacity + `cursor: not-allowed`, never removed from layout. Focus-visible uses the shared focus ring (§7.2) regardless of variant.

Corner radius: **4px** on buttons, inputs and the status badge. Sections and rows have square corners. Buttons are at least 44px high.

### 6.2 Legal-status badge

A pill, not a dot-and-label free-floating pair: icon + text in one bordered container, so the status is legible even in grayscale printouts or screen-reader-only contexts (icon has `aria-hidden`, text is the accessible name).

```
[ On the books, court rulings not checked ] — neutral, no icon: we hold no ruling on this law
[ ✓  Active ]                 — status-active-*, only when a recorded ruling left the law standing
[ ⊘  Repealed ]                — status-repealed-* (icon: slash/strike glyph, not an emoji)
[ ⚠  Struck down — see case ]  — status-struck-*, with inline link to the citation
```

- At least 36px high, 15px semibold in sentence case, 4px corner radius, 1px border in the status's border color.
- Icon set: simple geometric outline glyphs (check, slash, triangle) from a single icon library (e.g., Lucide/Heroicons outline) — never emoji, never filled "badge" ribbons, never a shield (shield iconography reads as "verified/trust," which overclaims what a court record is).
- "Struck down" always links to the case citation inline — the badge is never a dead end.

### 6.3 Rows and sections

- Lists of laws, results, topics and places are rows divided by 1px `border-subtle` rules. The whole row is the link where it opens one thing.
- Cards, card grids, shadows and boxes inside boxes are not used.
- A section's heading sits to the left of its content on wide screens where the content is a list to choose from (home, search).
- No colored left-border stripes.

### 6.3a Coverage marks

What we hold is shown as a full, half or empty circle in `ink-900`, always with the words "All of it", "Part of it" or "Not yet". Never the legal-status colors.

### 6.4 Disparity-panel data display

- Findings render as **text + sourced caption**, not charts, by default (the underlying data is curated prose findings, per `mvp-tech-spec.md`'s `demographic_impact_annotation` schema — not a time series). If a future chart is added (e.g., a state-comparison map), it uses the neutral palette only (`ink` scale + `accent-600` for the single highlighted item) — never a red/green "good/bad" gradient, which would reintroduce the fact/characterization conflation this whole panel exists to avoid.
- Caption format, every time, no exceptions: `Source Name, Year · Population studied: [text]` in small type, directly under the finding.

### 6.5 Search bar

- Single input, full width of its container, 48px height, joined to its button on wide screens. No placeholder: the two query styles are taught by a line under the field, which stays readable while someone types.
- No autosuggest dropdown styled as a chat/AI completion list — autosuggest results render as a plain bordered list matching search-results-page styling (citation + short snippet), not as "suggestions from the assistant."
- Search icon is a plain magnifying glass, left-aligned inside the input; no sparkle, no "ask AI" icon ever appears in or near this field.

### 6.6 Jurisdiction picker / map

- Default view is a **plain list** grouped by level (Federal, then states alphabetically, then DC) — the map is a secondary, optional visualization, not the only way to navigate, so the picker remains fully usable without any graphical map rendering (critical for low-end devices and screen readers, per the IA-simplicity goal in §8).
- Map fill colors: unselected states use `surface-2`; hover uses `accent-100`; selected/active state uses `accent-600` outline + `accent-100` fill. No choropleth color-by-metric on this picker — that visual language is reserved exclusively for the (separate, clearly labeled) disparity-comparison views, never for plain navigation.
- County/city clicks open the "County and city law" page (per `mvp-tech-spec.md` §1.2) — a plain outbound link to the relevant Municode/American Legal Publishing page, and a visible one-line line saying that we do not run those sites or check what is on them.

### 6.7 Review-tooling components (internal only — `apps/review`)

These are never shown to end users; they exist so a human editor can triage AI-drafted candidates before anything publishes (per `mvp-tech-spec.md` §6). Because an editor may have the public site open in one tab and the review tool in another, **the review tool has a white header instead of the public site's navy one, and these components use their own hex values, never the legal-status badge's reserved colors (§3.3)** — a screenshot of either surface should never be mistaken for the other.

**Citation-match state** (does the cited case actually resolve against CourtListener?) — a pill, same shape/sizing as the public badge (§6.2) but with distinct colors so it reads as "internal work item," not "public fact":

| State | Text | Background | Icon |
|---|---|---|---|
| Citation found | `accent-600` `#1B4F8F` | `accent-100` `#E6EEF7` | check-outline |
| Not found | `ink-700` `#2F3747` | `surface-2` `#E7EBF1` | question-outline (neutral — "not found" is a work item, not a failure) |
| Ambiguous (multiple matches) | `#92400E` (`review-amber-text`) | `#FDF3E7` (`review-amber-bg`) | alert-outline |
| Unknown (lookup not configured / lookup error) | `#92400E` (`review-amber-text`) | `#FDF3E7` (`review-amber-bg`) | alert-outline — same amber as Ambiguous: both need editor attention before the candidate can move forward |

**Candidate review state** (`ai_candidate` / `human_verified` / `rejected` from `case_statute_impact.verification_status`):

| State | Text | Background | Notes |
|---|---|---|---|
| Needs review (`ai_candidate`) | `ink-500` `#566073` | `surface-2` `#E7EBF1` | Default state for anything not yet actioned |
| Verified (`human_verified`) | `accent-700` `#143C6E` | `accent-100` `#E6EEF7` | Accent, not `status-active` green — this is an internal editorial action, not the public "Active" legal status |
| Rejected | `ink-700` `#2F3747` text, outline only | `surface-0` white | Same outline-not-filled treatment as the destructive button (§6.1) — a rejection should look deliberate, not alarming |

**Model confidence display** — render as a plain text label, never a numeric score or percentage bar (false precision invites over-trust in exactly the way `mvp-tech-spec.md` §6.2 warns against for LLM legal-claim candidates):

| Label | Text | Background |
|---|---|---|
| High confidence | `accent-600` `#1B4F8F` | `accent-100` `#E6EEF7` |
| Medium confidence | `#92400E` | `#FDF3E7` |
| Low confidence | `ink-500` `#566073` | `surface-2` `#E7EBF1` |

Confidence and citation-match pills sit next to each other in the review queue row, each independently labeled — never combined into one composite indicator, for the same reason the public-facing badge and disparity panel never combine (§5.2): a reviewer must be able to see "citation resolves" and "model is confident" as two separate, individually falsifiable signals, not one blended trust score.

---

## 7. Accessibility specifics

Baseline: **WCAG 2.2 AA**, verified, not assumed (§3.4 shows the math). Beyond the minimum floor:

### 7.1 Contrast

- Normal text ≥ 4.5:1 (all pairs in §3.4 clear this).
- Large text (≥24px regular or ≥19px bold) and UI components/icons ≥ 3:1.
- Status is never color-only: every badge state pairs a distinct icon shape **and** a text word with its color (§6.2).

### 7.2 Focus states

- One focus treatment, used everywhere, no per-component variation: a **2px solid `accent-600` outline, offset 2px from the element edge** (`outline-offset: 2px`), white on navy. Never remove `:focus` styling; never rely on `:focus-visible` alone without a fallback for browsers that don't support it.
- Tab order follows visual/reading order exactly: citation header → badge → Panel A → Panel B → Panel C, never jumping around the three-panel layout.
- All interactive elements (including the reading-level toggle and read-aloud button, §7.3) are reachable and operable by keyboard alone — verified by a keyboard-only pass before any surface ships, per the UX skill's accessibility checklist.

### 7.3 Reading-level toggle and read-aloud button

- **Placement:** both controls sit **beside Panel A's heading** (Plain-language summary) — not floating, not in a hamburger menu, not in the global header. They are scoped visually to the content they affect.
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

1. **Three entry points, no more, on the homepage:** search bar, jurisdiction browser (federal + state list/map), and a plain-language topic list (voting, school, work, family, police — per `research-report.md`'s own framing of how a fourth grader should be able to use this). No fourth "feature" competes for homepage attention. The topic list ends with one link to `/topics`, the full list in groups; each topic's page gives the main law in every place, federal first.
2. **Plain navigation labels, never clever ones.** "Search," "Browse by State," "Browse by Topic," "Text of the law," "Plain-Language Summary," "Legal Status," "Enforcement Disparities" — every label says exactly what it is. No "Explore," no "Discover," no "Insights."
3. **One primary action per screen.** The search results page's primary action is "open a result"; a statute page has no competing primary action (the reading-level toggle and read-aloud button are explicitly secondary, styled accordingly in §6.1/§7.3).
4. **Minimum choices per screen.** The jurisdiction picker defaults to a flat list, not a multi-step wizard; the reading-level toggle is binary, not a slider with many steps (§7.3); search has exactly one input, no advanced-search panel exposed by default.
5. **No feature requires understanding the product's internals to use.** A reader never needs to know what "human-reviewed" or "verification_status" means — those are review-pipeline mechanics (`mvp-tech-spec.md` §6); the UI's only observable promise is that what's shown has already cleared that bar. The UI never exposes an "unreviewed" or "draft" state to end users at all, because unreviewed content is never served to them in the first place.
6. **Everyday phrasing works, legal phrasing also works.** The hint under the search field (§6.5) is the single clearest expression of this: both "can police search my car" and "18 U.S.C. § 1001" are valid, equally first-class queries — the UI never signals that one query style is the "real" way to use the tool.

---

## 9. Summary table for implementers

| Decision | Value |
|---|---|
| UI/summary font | Public Sans |
| Legal-text font | Source Serif 4 |
| Base body size | 16px / 24px line-height |
| Plain-language summary size | 19px / 31px line-height |
| Statute text size | 18px / 30px line-height |
| Spacing unit | 4px multiples (4/8/16/24/32) |
| Corner radius | 4px on controls, none on sections |
| Primary accent | `#1B4F8F` |
| Gap above Panel C | ≥32px, distinct background tint |
| Focus ring | 2px solid `#1B4F8F`, 2px offset |
| Contrast floor | WCAG 2.2 AA (4.5:1 text / 3:1 UI) |
| AI-chatbot visual language | Banned outright (§2.1) |
| Emojis | Banned outright (§2.2) |
