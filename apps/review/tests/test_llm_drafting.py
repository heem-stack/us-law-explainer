"""The drafting call, through the real SDK with a stand-in for the network."""
import json

import anthropic
import httpx2
import pytest

from app.config import settings
from app.services import llm_drafting
from app.services.llm_drafting import DraftingError, draft_plain_language_summary


def sse(stop_reason, *texts):
    events = [("message_start", {"message": {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "served-model", "content": [],
        "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
    }})]
    for index, text in enumerate(texts):
        events += [
            ("content_block_start", {"index": index, "content_block": {"type": "text", "text": ""}}),
            ("content_block_delta", {"index": index, "delta": {"type": "text_delta", "text": text}}),
            ("content_block_stop", {"index": index}),
        ]
    events += [
        ("message_delta", {"delta": {"stop_reason": stop_reason, "stop_sequence": None}, "usage": {"output_tokens": 5}}),
        ("message_stop", {}),
    ]
    return "".join(f"event: {name}\ndata: {json.dumps({'type': name, **data})}\n\n" for name, data in events)


@pytest.fixture()
def api(monkeypatch):
    """Returns a function that sets the reply, and records the requests sent."""
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    requests = []

    def reply_with(response):
        def handle(request):
            requests.append(request)
            if isinstance(response, Exception):
                raise response
            return response

        monkeypatch.setattr(llm_drafting, "_client", lambda: anthropic.Anthropic(
            api_key="test-key", max_retries=0, base_url="https://api.test",
            http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handle)),
        ))
        return requests

    return reply_with


def stream_reply(*args):
    return httpx2.Response(200, headers={"content-type": "text/event-stream"}, text=sse(*args))


def test_returns_the_draft_and_the_model_that_wrote_it(api, monkeypatch):
    monkeypatch.setattr(settings, "draft_model", "chosen-model")
    requests = api(stream_reply("end_turn", "You may not enter."))
    draft = draft_plain_language_summary("Whoever enters shall be fined.", citation="18 U.S.C. § 1382")
    assert (draft.text, draft.model) == ("You may not enter.", "served-model")
    body = json.loads(requests[0].content)
    assert body["model"] == "chosen-model"
    assert "Whoever enters shall be fined." in body["messages"][0]["content"]
    assert "Use only the statute text" in body["system"] and "legal advice" in body["system"]


@pytest.mark.parametrize("reply", [("refusal",), ("max_tokens", "Half a"), ("end_turn",), ("end_turn", "  ")])
def test_unfinished_or_empty_replies_are_not_drafts(api, reply):
    api(stream_reply(*reply))
    with pytest.raises(DraftingError):
        draft_plain_language_summary("Text.", citation="c")


@pytest.mark.parametrize("status", [400, 401, 429, 500])
def test_api_errors_become_messages(api, status):
    api(httpx2.Response(status, json={"type": "error", "error": {"type": "x", "message": "m"}}))
    with pytest.raises(DraftingError):
        draft_plain_language_summary("Text.", citation="c")


def test_network_failure_becomes_a_message(api):
    api(httpx2.ConnectError("down"))
    with pytest.raises(DraftingError, match="Could not reach"):
        draft_plain_language_summary("Text.", citation="c")


def test_nothing_is_sent_without_a_key_or_for_unusable_text(api, monkeypatch):
    requests = api(stream_reply("end_turn", "x"))
    for text in ("", "x" * (llm_drafting.MAX_STATUTE_CHARS + 1)):
        with pytest.raises(DraftingError):
            draft_plain_language_summary(text, citation="c")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    with pytest.raises(DraftingError, match="ANTHROPIC_API_KEY"):
        draft_plain_language_summary("Text.", citation="c")
    assert requests == []


def test_case_links_are_not_drafted_by_a_model():
    assert not hasattr(llm_drafting, "draft_case_statute_candidate")
