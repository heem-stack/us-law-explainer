# Review & Verification Tooling

Owns the human-in-the-loop control plane described in `docs/mvp-tech-spec.md`
§6 — this is the most legally load-bearing part of the product.

Three pieces:
1. **Plain-language review queue** — editors review/edit LLM-drafted summaries
   before `human_reviewed = true` is set.
2. **Legal-status verification queue** — editors confirm an LLM-proposed
   `case_statute_impact` row against a CourtListener-verified citation before
   `verification_status = 'human_verified'` is set. A citation existing is not
   enough — the editor must confirm the case actually supports the claimed
   impact (courts have been known to be miscited by legal-AI tools at a
   17–33% rate even when the citation itself is real).
3. **Curated disparity-dataset loader** — for MVP, disparity annotations are
   hand-transcribed from named sources (USSC, Guttmacher, Brennan Center,
   MAP), never AI-generated. This tool is for editorial staff to add/edit
   those records with mandatory `source_name`, `source_url`, `source_year`,
   and `population_studied` fields.

Nothing from this tool's queues reaches the public API/frontend until an
editor approves it — enforce this at the database/API layer, not just in
this tool's own UI.
