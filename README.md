# US Law Explainer (MVP: Federal + State)

A free, public web app that lets anyone browse and search federal and state law in
plain language, see whether a law is still good law (vs. struck down by a court),
and see documented, cited data on how a law's enforcement differs by race,
ethnicity, gender, age, or geography.

Full background:
- [`docs/research-report.md`](docs/research-report.md) — the research behind the product concept
- [`docs/mvp-tech-spec.md`](docs/mvp-tech-spec.md) — the full MVP technical specification

This repo is a monorepo, split into five independent workstreams so they can be
built in parallel without touching each other's files:

| Workstream | Path | Owns |
|---|---|---|
| **1. Backend API + DB schema** | `apps/api/` | PostgreSQL schema (`jurisdiction`, `code_node`, `statute_version`, `case_statute_impact`, `plain_language_summary`, `demographic_impact_annotation`, `citation_edge`), migrations, REST API, hybrid search (tsvector + pgvector) |
| **2. Frontend** | `apps/web/` | Next.js app: search, browse-by-jurisdiction, statute detail page, legal-status badge UI, disparity panel UI, reading-level toggle, accessibility (WCAG 2.2 AA) |
| **3. Federal ingestion pipeline** | `apps/ingestion/federal/` | USLM XML (U.S. Code), eCFR API, GovInfo bulk data, Congress.gov API — ETL into the API's schema |
| **4. State ingestion pipeline** | `apps/ingestion/state/` | 50-state format audit, LegiScan integration (bill-tracking context), per-state statute-text adapters (NY Open Legislation API first, then tier A/B states per the audit) |
| **5. Review & verification tooling** | `apps/review/` | Admin queue for plain-language summary review, legal-status verification against CourtListener, curated disparity-dataset loader (USSC/Guttmacher/Brennan Center/MAP) |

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
Copy `.env.example` to `.env` and fill in API keys before running any ingestion
pipeline locally.

## License

Primary law text ingested by this project is U.S. government material and is
public domain. This project's own code is licensed under [TBD — recommend MIT or
Apache 2.0 for code; CC0/PDDL for derived plain-language content, per the research
report's licensing section]. Platform-original plain-language summaries and
curated disparity annotations are intended for maximum civic reuse.

**Before public launch:** outside counsel review of the UPL and defamation-adjacent
risk areas described in `docs/mvp-tech-spec.md` §11 is a hard gate, not optional.
