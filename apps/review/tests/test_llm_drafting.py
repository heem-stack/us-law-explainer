"""Smoke coverage for app/services/llm_drafting.py.

These functions are a reference shape for apps/ingestion to copy -- nothing in
this codebase calls them (see the module docstring). That makes them easy to
silently break (a typo, an import error) without any test ever noticing. This
file exists only to catch that: it does not test drafting behavior, because
there isn't any yet.
"""
import pytest

from app.services.llm_drafting import draft_case_statute_candidate, draft_plain_language_summary


def test_draft_plain_language_summary_raises_not_implemented():
    with pytest.raises(NotImplementedError):
        draft_plain_language_summary("some statute text")


def test_draft_case_statute_candidate_raises_not_implemented():
    with pytest.raises(NotImplementedError):
        draft_case_statute_candidate("some statute text", "some case law excerpt")
