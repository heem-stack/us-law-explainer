"""LangSmith instrumentation for this package's LLM-drafting calls.

THIS IS A DELIBERATE, DOCUMENTED COPY of
apps/review/app/services/llm_tracing.py, not an import of it. apps/review
is not an installable package (no pyproject.toml; its top-level module is
the generic name `app`, which would collide with other apps in this
monorepo on sys.path), and -- more importantly -- that module does
`from app.config import settings`, which is apps/review's OWN config
singleton, resolving apps/review's OWN .env relative to apps/review's
process cwd. Importing it directly would silently couple this package's
tracing behavior to apps/review's settings instead of this package's own
(drafting.config.settings), which is worse than copying ~20 lines. If
apps/review's tracing wrapper ever changes, this copy needs to be updated
by hand to match -- it is not kept in sync automatically.

(apps/review/app/services/flesch_kincaid.py, by contrast, has zero config
coupling, so drafting/llm_drafting.py genuinely imports that one instead of
copying it.)

Tracing is opt-in via LANGSMITH_TRACING and must never be load-bearing for
correctness: if langsmith isn't installed, isn't configured, or the network
call to it fails, `traceable_llm_call` falls back to a plain pass-through
decorator so drafting keeps working with no tracing at all.
"""
import functools
import os

from drafting.config import settings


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
        def draft_plain_language_summary(statute_text: str) -> DraftResult:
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
