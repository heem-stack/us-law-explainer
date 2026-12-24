"""LangSmith instrumentation for the LLM calls this app's review pipelines draft
candidates from (the plain-language drafter and the case-statute-link drafter).

Tracing is opt-in via LANGSMITH_TRACING and must never be load-bearing for
correctness: if langsmith isn't installed, isn't configured, or the network
call to it fails, `traceable_llm_call` falls back to a plain pass-through
decorator so the review queues keep working with no tracing at all. Observability
is for debugging the drafting pipeline later, not a dependency of the safety gate
(the gate is human_reviewed / verification_status, enforced in the routers).
"""
import functools
import os

from app.config import settings


def _configure_environment() -> None:
    if settings.langsmith_tracing:
        os.environ.setdefault("LANGSMITH_TRACING", "true")
        if settings.langsmith_api_key:
            os.environ.setdefault("LANGSMITH_API_KEY", settings.langsmith_api_key)
        os.environ.setdefault("LANGSMITH_PROJECT", settings.langsmith_project)


def traceable_llm_call(run_type: str = "llm", name: str | None = None):
    """Decorator for a function that calls an LLM to draft review-queue candidates.

    Usage:
        @traceable_llm_call(run_type="llm", name="draft_plain_language_summary")
        def draft_plain_language_summary(statute_text: str) -> str:
            ...
    """

    def decorator(fn):
        if not settings.langsmith_tracing:
            return fn

        _configure_environment()
        try:
            from langsmith import traceable
        except ImportError:
            return fn

        # langsmith batches and ships traces asynchronously in a background thread,
        # so a network hiccup there does not block or fail this call -- no need to
        # wrap the call itself in a fallback (which would risk re-running the LLM
        # call, e.g. double-billing the Claude API, if it ever triggered).
        return functools.wraps(fn)(traceable(run_type=run_type, name=name or fn.__name__)(fn))

    return decorator
