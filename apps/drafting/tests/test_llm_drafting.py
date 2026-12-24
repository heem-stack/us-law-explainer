"""Tests drafting.llm_drafting.draft_plain_language_summary against a fake
Ollama client -- never a real local Ollama call."""
import pytest

from drafting.llm_drafting import DraftingError, _clean_draft_text, draft_plain_language_summary


class FakeOllamaClient:
    """Returns each entry in `texts` in order, one per .chat() call, so a
    test can script a first-draft-then-retry sequence."""

    def __init__(self, texts: list[str]):
        self._texts = list(texts)
        self.calls: list[dict] = []

    def chat(self, *, model: str, system: str, user_message: str) -> str:
        self.calls.append({"model": model, "system": system, "user_message": user_message})
        return self._texts.pop(0)


class UnreachableOllamaClient:
    def check_reachable(self):
        raise DraftingError("Ollama is not reachable at http://localhost:11434 (simulated)")


# Scores inside the 4th-6th grade Flesch-Kincaid band (verified by actually
# running it through drafting.flesch_kincaid_source.flesch_kincaid_grade,
# not assumed -- grade 4.0).
SIMPLE_DRAFT = (
    "This law tells how new rules are made by officials. They must follow a "
    "few steps before any rule can start. Judges use these steps when an "
    "old rule is unclear."
)

# Long words and long sentences push the grade level well above 6 -- used to
# exercise the retry path.
COMPLEX_DRAFT = (
    "This provision establishes the comprehensive procedural framework governing "
    "the promulgation, implementation, and subsequent judicial interpretation of "
    "legislative enactments within the applicable jurisdictional constraints "
    "enumerated throughout the preceding codification."
)


def test_drafts_within_band_on_first_attempt_without_retry():
    client = FakeOllamaClient([SIMPLE_DRAFT])

    result = draft_plain_language_summary("some statute text", client=client)

    assert result.summary_text == SIMPLE_DRAFT
    assert result.in_band is True
    assert result.attempts == 1
    assert len(client.calls) == 1


def test_retries_once_when_first_draft_misses_the_band():
    client = FakeOllamaClient([COMPLEX_DRAFT, SIMPLE_DRAFT])

    result = draft_plain_language_summary("some statute text", client=client)

    assert result.summary_text == SIMPLE_DRAFT
    assert result.in_band is True
    assert result.attempts == 2
    assert len(client.calls) == 2
    # the retry call must include feedback referencing the first grade, and
    # must still carry the original statute text so the model isn't drafting
    # blind on the second attempt -- but must NOT re-send the previous draft
    # in full: on real statute text that doubled the retry call's prompt
    # size (and thus its latency on CPU-only inference) for no benefit the
    # pilot data ever showed.
    retry_prompt = client.calls[1]["user_message"]
    assert "some statute text" in retry_prompt
    assert COMPLEX_DRAFT not in retry_prompt


def test_gives_up_after_max_attempts_still_returns_last_draft_out_of_band():
    client = FakeOllamaClient([COMPLEX_DRAFT, COMPLEX_DRAFT])

    result = draft_plain_language_summary(
        "some statute text", max_attempts=2, client=client
    )

    assert result.summary_text == COMPLEX_DRAFT
    assert result.in_band is False
    assert result.attempts == 2
    assert len(client.calls) == 2


def test_empty_response_raises_drafting_error():
    client = FakeOllamaClient([""])

    with pytest.raises(DraftingError):
        draft_plain_language_summary("some statute text", client=client)


def test_unreachable_ollama_raises_drafting_error_when_no_client_given(monkeypatch):
    from drafting import llm_drafting

    monkeypatch.setattr(llm_drafting, "OllamaClient", lambda *a, **k: UnreachableOllamaClient())

    with pytest.raises(DraftingError):
        draft_plain_language_summary("some statute text")


def test_max_attempts_must_be_positive():
    client = FakeOllamaClient([SIMPLE_DRAFT])
    with pytest.raises(ValueError):
        draft_plain_language_summary("x", max_attempts=0, client=client)


def test_model_used_is_recorded_on_the_result():
    client = FakeOllamaClient([SIMPLE_DRAFT])

    result = draft_plain_language_summary(
        "some statute text", model="llama3.1:8b", client=client
    )

    assert result.model_used == "llama3.1:8b"


def test_clean_draft_text_strips_preamble_and_markdown():
    """Confirmed on the real pilot batch: llama3.1:8b ignores SYSTEM_PROMPT's
    "no preamble, no markdown" instruction more often than not."""
    raw = (
        "Here is the rewritten text at a 4th-6th grade level:\n\n"
        "* **Officer**: Someone who is allowed by law to do a job.\n"
        "* **Writing**: Anything that can be printed or typed."
    )
    cleaned = _clean_draft_text(raw)

    assert "Here is" not in cleaned
    assert "**" not in cleaned
    assert not cleaned.startswith("*")
    assert "Officer: Someone who is allowed by law to do a job." in cleaned


def test_clean_draft_text_leaves_plain_text_unchanged():
    plain = "This law tells how new rules are made by officials."
    assert _clean_draft_text(plain) == plain


def test_draft_result_is_cleaned_of_preamble_before_scoring():
    raw_with_preamble = (
        "Here's the simplified version:\n\n" + SIMPLE_DRAFT
    )
    client = FakeOllamaClient([raw_with_preamble])

    result = draft_plain_language_summary("some statute text", client=client)

    assert result.summary_text == SIMPLE_DRAFT
    assert "Here's" not in result.summary_text
