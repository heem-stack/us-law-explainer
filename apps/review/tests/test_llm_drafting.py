"""The drafting call, with a stand-in for the model server."""
import json

import httpx
import pytest

from app.config import settings
from app.services import draft_prompts, llm_drafting
from app.services.llm_drafting import DraftingError, draft_plain_language_summary


@pytest.fixture()
def server(monkeypatch):
    """Returns a function that sets the replies, and records the requests sent.

    `rewrites` are the writer's replies, `verdicts` the checker's, `judged` what it says
    about its own complaints and `close` those of the writer that stays closer to the law, in order; the last one is repeated.
    Anything but text is sent as it is, or raised."""
    monkeypatch.setattr(settings, "draft_model_url", "http://model.test/v1/")
    monkeypatch.setattr(settings, "draft_model", "some-model")
    requests = []

    def reply_with(*rewrites, verdicts=("SAME",), close=("",), judged=("1. It matters. REAL",)):
        queues = {draft_prompts.WRITER: list(rewrites), draft_prompts.CHECKER: list(verdicts),
                  draft_prompts.JUDGE: list(judged), draft_prompts.CLOSE_WRITER: list(close)}

        def handle(request):
            requests.append(request)
            queue = queues[json.loads(request.content)["messages"][0]["content"]]
            response = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(response, Exception):
                raise response
            return reply(response) if isinstance(response, str) else response

        monkeypatch.setattr(llm_drafting, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handle)))
        return requests

    return reply_with


def reply(text, finish="stop", tokens=5000):
    return httpx.Response(200, json={
        "choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": finish}],
        "usage": {"prompt_tokens": tokens},
    })


def asked(requests, system):
    messages = [json.loads(r.content)["messages"] for r in requests]
    return [m[1]["content"] for m in messages if m[0]["content"] == system]


def test_a_rewrite_that_passes_the_checks_is_the_draft(server):
    requests = server("<think>Hm.</think>\nA person who enters **must** pay a fine.")
    draft = draft_plain_language_summary("Whoever enters shall be fined.", citation="18 U.S.C. § 1382", heading="Entering")
    assert (draft.text, draft.model) == ("A person who enters must pay a fine.", "some-model")
    assert len(requests) == 2  # one to write, one to check
    for request in requests:
        assert str(request.url) == "http://model.test/v1/chat/completions"
        assert "authorization" not in request.headers  # so no paid service would answer
    (written,), (checked,) = asked(requests, draft_prompts.WRITER), asked(requests, draft_prompts.CHECKER)
    assert "Whoever enters shall be fined." in written and "18 U.S.C. § 1382, Entering" in written
    assert "<rewrite>\nA person who enters must pay a fine.\n</rewrite>" in checked


def test_an_empty_thought_is_not_part_of_the_draft(server):
    server("<|channel>thought\n<channel|>The tenant must pay.", verdicts=("<|channel>thought\n<channel|>SAME",))
    assert draft_plain_language_summary("The tenant shall pay.", citation="c").text == "The tenant must pay."


def test_each_part_is_rewritten_on_its_own_and_keeps_its_label(server):
    requests = server("The tenant pays.", "The landlord repairs.")
    draft = draft_plain_language_summary("(a) The tenant shall pay.\n(b) The landlord shall repair.", citation="c")
    assert draft.text == "(a) The tenant pays.\n\n(b) The landlord repairs."
    assert ["<part>\n(a) The tenant shall pay.\n</part>" in m for m in asked(requests, draft_prompts.WRITER)] == [True, False]


def test_what_the_rules_and_the_checker_find_goes_back_to_the_writer(server):
    requests = server("The tenant has 60 days.", "The landlord has 30 days.", "The tenant has 30 days.",
                      verdicts=("SAME", "PROBLEM: the law says the tenant", "SAME"))
    draft = draft_plain_language_summary("The tenant has 30 days.", citation="c")
    assert draft.text == "The tenant has 30 days."
    _, second, third = asked(requests, draft_prompts.WRITER)
    assert "The tenant has 60 days." in second and "numbers left out: 30" in second
    assert "The landlord has 30 days." in third and "- the law says the tenant" in third


TWO_PARTS = "(a) The tenant shall pay.\n(b) The landlord shall repair."


def test_a_part_whose_plain_version_never_passes_is_written_closer_to_the_law(server):
    wrong = ("PROBLEM: wrong",) * llm_drafting.MAX_TRIES
    requests = server("The tenant pays.", "One.", "Two.", "Three.", verdicts=("SAME", *wrong, "SAME"), close=("The landlord must repair.",))
    assert draft_plain_language_summary(TWO_PARTS, citation="c").text == "(a) The tenant pays.\n\n(b) The landlord must repair."
    assert len(asked(requests, draft_prompts.WRITER)) == 1 + llm_drafting.MAX_TRIES


def test_a_part_that_never_passes_is_shown_in_the_laws_own_words(server):
    server("The tenant pays.", "One.", "Two.", "Three.", verdicts=("SAME", "PROBLEM: wrong"), close=("The landlord must repair.",))
    draft = draft_plain_language_summary(TWO_PARTS, citation="c")
    assert draft.text == "(a) The tenant pays.\n\n(b) In the law's own words: The landlord shall repair."


LONG = "The landlord " + "very " * llm_drafting.LONG_SENTENCE + "gladly repairs."


def test_a_right_but_long_sentence_goes_back_to_the_writer(server):
    requests = server(LONG, "The landlord repairs.")
    assert draft_plain_language_summary("The landlord shall repair.", citation="c").text == "The landlord repairs."
    assert "this sentence is long" in asked(requests, draft_prompts.WRITER)[1]


def test_a_right_but_long_version_beats_a_short_wrong_one(server):
    server(LONG, "The tenant repairs.", verdicts=("SAME", "PROBLEM: wrong"))
    assert draft_plain_language_summary("The landlord shall repair.", citation="c").text == LONG


def test_a_right_version_with_hard_words_is_reworded_once_and_kept_if_that_fails(server):
    requests = server("The landlord must repair pursuant to the lease.", "The tenant must repair.", verdicts=("SAME", "PROBLEM: wrong"))
    draft = draft_plain_language_summary("The landlord shall repair pursuant to the lease.", citation="c")
    assert draft.text == "The landlord must repair pursuant to the lease."
    assert "hard words" in asked(requests, draft_prompts.WRITER)[1] and len(asked(requests, draft_prompts.WRITER)) == 2


def test_only_complaints_the_model_stands_by_go_back_to_the_writer(server):
    requests = server("The tenant pays.", "The tenant must pay.", verdicts=("PROBLEM: must\nPROBLEM: who pays", "SAME"),
                      judged=("1. Same meaning. NOT REAL\n2. Another person pays. REAL",))
    assert draft_plain_language_summary("The tenant shall pay.", citation="c").text == "The tenant must pay."
    again = asked(requests, draft_prompts.WRITER)[1]
    assert "- who pays" in again and "- must" not in again
    assert "1. must\n2. who pays" in asked(requests, draft_prompts.JUDGE)[0]


def test_a_version_is_kept_when_every_complaint_is_taken_back(server):
    requests = server("The tenant must pay.", verdicts=("PROBLEM: must is not shall",), judged=("1. Same meaning. NOT REAL.",))
    assert draft_plain_language_summary("The tenant shall pay.", citation="c").text == "The tenant must pay."
    assert len(asked(requests, draft_prompts.WRITER)) == 1


def test_a_label_the_writer_repeats_is_not_shown_twice(server):
    server("(a) The tenant pays.", "The landlord repairs.")
    assert draft_plain_language_summary(TWO_PARTS, citation="c").text == "(a) The tenant pays.\n\n(b) The landlord repairs."


def test_a_checker_that_gives_no_clear_answer_is_not_a_pass(server):
    server("The tenant pays.", verdicts=("I am not sure.",))
    with pytest.raises(DraftingError, match="passed the checks"):
        draft_plain_language_summary("The tenant shall pay.", citation="c")


def test_legal_terms_that_stay_are_explained_by_the_list_not_the_model(server):
    requests = server("The creditor must sign.")
    draft = draft_plain_language_summary("The creditor shall sign.", citation="c")
    assert draft.text == "The creditor must sign.\n\nWords to know:\n- creditor: someone who is owed money"
    assert "without explaining them" in asked(requests, draft_prompts.WRITER)[0]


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
    server(reply("A summary of the end of the law.", tokens=1000))
    with pytest.raises(DraftingError, match="only part"):
        draft_plain_language_summary("word " * 2000, citation="c")


@pytest.mark.parametrize("error, message", [(httpx.ConnectError("down"), "Could not reach"), (httpx.ReadTimeout("slow"), "too long")])
def test_network_failure_becomes_a_message(server, error, message):
    server(error)
    with pytest.raises(DraftingError, match=message):
        draft_plain_language_summary("Text.", citation="c")


def test_nothing_is_sent_without_a_model_or_for_unusable_text(server, monkeypatch):
    requests = server("x")
    for text in ("", " \n", "x" * (llm_drafting.MAX_STATUTE_CHARS + 1)):
        with pytest.raises(DraftingError):
            draft_plain_language_summary(text, citation="c")
    monkeypatch.setattr(settings, "draft_model_url", "")
    with pytest.raises(DraftingError, match="DRAFT_MODEL_URL"):
        draft_plain_language_summary("Text.", citation="c")
    assert requests == []


def test_case_links_are_not_drafted_by_a_model():
    assert not hasattr(llm_drafting, "draft_case_statute_candidate")
