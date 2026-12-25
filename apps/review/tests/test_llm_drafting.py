"""The drafting call, with a stand-in for the model server."""
import json

import httpx
import pytest

from app.config import settings
from app.services import llm_drafting
from app.services.llm_drafting import DraftingError, draft_plain_language_summary


@pytest.fixture()
def server(monkeypatch):
    """Returns a function that sets the reply, and records the requests sent."""
    monkeypatch.setattr(settings, "draft_model_url", "http://model.test/v1/")
    monkeypatch.setattr(settings, "draft_model", "some-model")
    requests = []

    def reply_with(response):
        def handle(request):
            requests.append(request)
            if isinstance(response, Exception):
                raise response
            return response

        monkeypatch.setattr(llm_drafting, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handle)))
        return requests

    return reply_with


def reply(text, finish="stop", tokens=500):
    return httpx.Response(200, json={
        "choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": finish}],
        "usage": {"prompt_tokens": tokens},
    })


def test_returns_the_draft_and_sends_only_the_law_and_the_rules(server):
    requests = server(reply("<think>Hm.</think>\nYou may not enter."))
    draft = draft_plain_language_summary("Whoever enters shall be fined.", citation="18 U.S.C. § 1382")
    assert (draft.text, draft.model) == ("You may not enter.", "some-model")
    (request,) = requests
    assert str(request.url) == "http://model.test/v1/chat/completions"
    assert "authorization" not in request.headers  # so no paid service would answer
    system, user = json.loads(request.content)["messages"]
    assert "Whoever enters shall be fined." in user["content"]
    assert "Use only the statute text" in system["content"] and "legal advice" in system["content"]


@pytest.mark.parametrize("response", [
    reply("Half a", finish="length"), reply(""), reply(None), reply("  "), reply("<think>never finished"),
    httpx.Response(200, text="<html>"), httpx.Response(200, json={"choices": []}), httpx.Response(200, json=[]),
    httpx.Response(404), httpx.Response(500),
])
def test_unfinished_empty_or_broken_replies_are_not_drafts(server, response):
    server(response)
    with pytest.raises(DraftingError):
        draft_plain_language_summary("Text.", citation="c")


def test_a_law_the_server_cut_short_is_refused(server):
    server(reply("A summary of the end of the law.", tokens=2000))
    with pytest.raises(DraftingError, match="only part"):
        draft_plain_language_summary("word " * 7000, citation="c")


@pytest.mark.parametrize("error, message", [(httpx.ConnectError("down"), "Could not reach"), (httpx.ReadTimeout("slow"), "too long")])
def test_network_failure_becomes_a_message(server, error, message):
    server(error)
    with pytest.raises(DraftingError, match=message):
        draft_plain_language_summary("Text.", citation="c")


def test_nothing_is_sent_without_a_model_or_for_unusable_text(server, monkeypatch):
    requests = server(reply("x"))
    for text in ("", "x" * (llm_drafting.MAX_STATUTE_CHARS + 1)):
        with pytest.raises(DraftingError):
            draft_plain_language_summary(text, citation="c")
    monkeypatch.setattr(settings, "draft_model_url", "")
    with pytest.raises(DraftingError, match="DRAFT_MODEL_URL"):
        draft_plain_language_summary("Text.", citation="c")
    assert requests == []


def test_case_links_are_not_drafted_by_a_model():
    assert not hasattr(llm_drafting, "draft_case_statute_candidate")
