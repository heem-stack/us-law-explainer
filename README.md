# US Law Explainer (MVP: Federal + State)

A free, public web app that lets anyone browse and search federal and state law in
plain language, see verified court rulings on a law where we have recorded them,
and see documented, cited data on how a law's enforcement differs by race,
ethnicity, gender, age, or geography.

Full background:
- [`docs/research-report.md`](docs/research-report.md) — the research behind the product concept
- [`docs/mvp-tech-spec.md`](docs/mvp-tech-spec.md) — the full MVP technical specification

This repo is a monorepo, split into four independent workstreams so they can be
built in parallel without touching each other's files:

| Workstream | Path | Owns |
|---|---|---|
| **1. Backend API + DB schema** | `apps/api/` | PostgreSQL schema (`jurisdiction`, `code_node`, `statute_version`, `case_statute_impact`, `plain_language_summary`, `demographic_impact_annotation`, `citation_edge`), migrations, REST API, search |
| **2. Frontend** | `apps/web/` | Next.js app: search, browse-by-jurisdiction, statute detail page, legal-status badge UI, disparity panel UI, reading-level toggle, accessibility (WCAG 2.2 AA) |
| **3. Law data engine** | `apps/ingestion/engine/` | Loads the Constitution, U.S. Code, Code of Federal Regulations and state codes, keeps every earlier version, and records what is and is not covered |
| **4. Review & verification tooling** | `apps/review/` | Admin queue for plain-language summary review, legal-status verification against CourtListener, curated disparity-dataset loader (USSC/Guttmacher/Brennan Center/MAP) |

## Hard product rules (do not violate these when building any workstream)

1. **No unreviewed AI claim ever reaches an end user.** Every `plain_language_summary`
   needs `human_reviewed = true`. Every `case_statute_impact` needs
   `verification_status = 'human_verified'`. Enforce this at the API layer, not just the UI.
2. **Fact and characterization are visually separate.** A legal-status badge (sourced
   to a court holding) and a disparity-panel finding (sourced to a named dataset) are
   never merged into one score or one sentence.
3. **No individualized legal advice.** This is a legal-information tool. Nothing in
   copy or UI should read as "based on your situation, you should...".
4. **Local law (county/city) is out of scope for MVP.** Show an outbound link to the
   relevant Municode/American Legal Publishing page with a "not covered by this
   platform" disclaimer instead of attempting ingestion.
5. **Primary law text is public domain; respect vendor ToS for anything else.**
   Never bulk-scrape Municode/American Legal Publishing directly.

## Getting started

Each workstream has its own `README.md` in its directory with setup instructions.
Copy `.env.example` to `.env` for local settings.

## License

Primary law text ingested by this project is U.S. government material and is
public domain. State codes come from a compilation under CC BY 4.0, whose credit
and license link must stay on every page that shows them.

No license has been chosen for this project's own code yet, so by default nobody
else may reuse it. The site's terms of use (`apps/web/src/app/terms/page.tsx`)
say how its summaries may be used.

## Legal pages

Terms, privacy, accessibility, contact and credits live in `apps/web/src/app/`.
The owner, contact address and "last updated" date are in
`apps/web/src/lib/site.ts`. The privacy notice describes what the site really
does: anyone who adds analytics, cookies, accounts, a form, a new hosting
company or logging of searches must change it in the same pull request.

**Still open:** outside counsel review of the UPL and defamation-adjacent
risk areas described in `docs/mvp-tech-spec.md` §11 has not happened. It was meant to
come before public launch, and the legal pages do not replace it.
