"""Tests drafting.llm_drafting.draft_plain_language_summary against a fake
Anthropic client -- never a real Claude API call."""
from dataclasses import dataclass

import pytest

from drafting import llm_drafting
from drafting.llm_drafting import DraftingError, draft_plain_language_summary


@dataclass
class FakeTextBlock:
    text: str
    type: str = "text"


@dataclass
class FakeMessage:
    content: list[FakeTextBlock]


class FakeAnthropicClient:
    """Returns each entry in `texts` in order, one per .messages.create()
    call, so a test can script a first-draft-then-retry sequence."""

    def __init__(self, texts: list[str]):
        self._texts = list(texts)
        self.calls: list[dict] = []

    class _Messages:
        def __init__(self, outer: "FakeAnthropicClient"):
            self._outer = outer

        def create(self, **kwargs):
            self._outer.calls.append(kwargs)
            text = self._outer._texts.pop(0)
            return FakeMessage(content=[FakeTextBlock(text=text)])

    @property
    def messages(self):
        return self._Messages(self)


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
    client = FakeAnthropicClient([SIMPLE_DRAFT])

    result = draft_plain_language_summary("some statute text", client=client)

    assert result.summary_text == SIMPLE_DRAFT
    assert result.in_band is True
    assert result.attempts == 1
    assert len(client.calls) == 1


def test_retries_once_when_first_draft_misses_the_band():
    client = FakeAnthropicClient([COMPLEX_DRAFT, SIMPLE_DRAFT])

    result = draft_plain_language_summary("some statute text", client=client)

    assert result.summary_text == SIMPLE_DRAFT
    assert result.in_band is True
    assert result.attempts == 2
    assert len(client.calls) == 2
    # the retry call must include feedback referencing the first grade, and
    # must still carry the original statute text so the model isn't drafting
    # blind on the second attempt
    retry_prompt = client.calls[1]["messages"][0]["content"]
    assert "some statute text" in retry_prompt
    assert COMPLEX_DRAFT in retry_prompt


def test_gives_up_after_max_attempts_still_returns_last_draft_out_of_band():
    client = FakeAnthropicClient([COMPLEX_DRAFT, COMPLEX_DRAFT])

    result = draft_plain_language_summary(
        "some statute text", max_attempts=2, client=client
    )

    assert result.summary_text == COMPLEX_DRAFT
    assert result.in_band is False
    assert result.attempts == 2
    assert len(client.calls) == 2


def test_empty_response_raises_drafting_error():
    client = FakeAnthropicClient([""])

    with pytest.raises(DraftingError):
        draft_plain_language_summary("some statute text", client=client)


def test_missing_api_key_raises_drafting_error_when_no_client_given(monkeypatch):
    monkeypatch.setattr(llm_drafting.settings, "anthropic_api_key", "")

    with pytest.raises(DraftingError):
        draft_plain_language_summary("some statute text")


def test_max_attempts_must_be_positive():
    client = FakeAnthropicClient([SIMPLE_DRAFT])
    with pytest.raises(ValueError):
        draft_plain_language_summary("x", max_attempts=0, client=client)


def test_model_used_is_recorded_on_the_result():
    client = FakeAnthropicClient([SIMPLE_DRAFT])

    result = draft_plain_language_summary(
        "some statute text", model="claude-sonnet-5-6", client=client
    )

    assert result.model_used == "claude-sonnet-5-6"
