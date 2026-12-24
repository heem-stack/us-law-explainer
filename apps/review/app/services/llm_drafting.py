"""Reference shape for the LLM-drafting calls that feed this review tool's queues.

apps/ingestion/* owns the real drafting pipeline that calls the Claude API against
freshly-ingested statute text; these functions exist purely as a concrete,
already-traced reference for that pipeline to copy -- a worked example of the
@traceable_llm_call wrapping convention, not a working implementation. Nothing in
this codebase calls them: not app/routers/ (the review queues only ever read rows
that already exist in plain_language_summary / case_statute_impact) and not
seed/seed_data.py either (its demo rows are inserted directly via SQLAlchemy, not
drafted through these functions). tests/test_llm_drafting.py only checks that the
module imports cleanly and that each function still raises NotImplementedError as
documented -- it is not exercised by anything beyond that.
"""
from app.services.llm_tracing import traceable_llm_call


@traceable_llm_call(run_type="llm", name="draft_plain_language_summary")
def draft_plain_language_summary(statute_text: str, *, model: str = "claude-sonnet-5-6") -> str:
    """Placeholder for the real Claude API call an ingestion pipeline would make.

    Real implementation would call the Claude API with a prompt instructing a
    4th-6th grade reading level and return the drafted text for Flesch-Kincaid
    scoring and human review -- never publish directly (mvp-tech-spec.md §6.1).
    """
    raise NotImplementedError(
        "Wire this up to the Claude API in the ingestion pipeline that owns drafting. "
        "This function exists so the call is traced under the same @traceable_llm_call "
        "wrapper the review tool's seed data and docs reference."
    )


@traceable_llm_call(run_type="llm", name="draft_case_statute_candidate")
def draft_case_statute_candidate(statute_text: str, case_law_excerpt: str, *, model: str = "claude-sonnet-5-6") -> dict:
    """Placeholder for the real Claude API call that proposes a case_statute_impact
    candidate row (case_name, case_citation, impact_type) from cross-referencing
    statute text against case law text. Output always lands at
    verification_status='ai_candidate' and must clear both the CourtListener
    existence check and a human editor's sign-off before it is ever
    'human_verified' (mvp-tech-spec.md §6.2).
    """
    raise NotImplementedError(
        "Wire this up to the Claude API in the ingestion pipeline that owns drafting."
    )
