"""Rejecting, reopening and withdrawing summaries."""
import pytest

from app.models import PlainLanguageSummary

QUEUE = "/review/plain-language"


@pytest.fixture()
def summary(db_session, add_law):
    row = PlainLanguageSummary(statute_version_id=add_law().id, summary_text="First draft.", model_used="m")
    db_session.add(row)
    db_session.commit()
    return row


def decide(client, summary, decision, text="First draft.", **kwargs):
    return client.post(f"{QUEUE}/{summary.id}", data={"summary_text": text, "decision": decision}, **kwargs)


def test_rejected_summary_leaves_the_queue_and_is_listed_as_rejected(client, db_session, summary):
    decide(client, summary, "reject")
    assert "Nothing waiting for review" in client.get(QUEUE).text
    assert str(summary.id) in client.get(f"{QUEUE}?show=rejected").text
    db_session.refresh(summary)
    assert summary.human_reviewed is False
    assert summary.reviewed_by == "editor1" and summary.reviewed_at is not None


def test_reject_keeps_the_stored_text_and_works_with_an_empty_box(client, db_session, summary):
    assert decide(client, summary, "reject", text="").status_code == 200
    db_session.refresh(summary)
    assert summary.summary_text == "First draft." and summary.reviewed_at is not None


def test_saving_a_rejected_summary_reopens_it(client, db_session, summary):
    decide(client, summary, "reject")
    decide(client, summary, "save_edit", text="Better.")
    db_session.refresh(summary)
    assert summary.reviewed_at is None and summary.summary_text == "Better."
    assert str(summary.id) in client.get(QUEUE).text


def test_editing_an_approved_summary_puts_it_back_in_the_queue(client, db_session, summary):
    decide(client, summary, "approve")
    assert str(summary.id) in client.get(f"{QUEUE}?show=approved").text
    decide(client, summary, "save_edit", text="Changed.")
    db_session.refresh(summary)
    assert summary.human_reviewed is False and summary.reviewed_at is None
    assert str(summary.id) in client.get(QUEUE).text


@pytest.mark.parametrize("first,second", [("reject", "approve"), ("reject", "reject"), ("approve", "approve")])
def test_a_stale_page_cannot_overrule_a_decision(client, db_session, summary, first, second):
    decide(client, summary, first, text="Decided text.")
    response = decide(client, summary, second, text="Stale text.", auth=("editor2", "pw-two"))
    assert response.status_code == 409
    db_session.refresh(summary)
    assert summary.human_reviewed is (first == "approve")
    assert summary.reviewed_by == "editor1" and summary.summary_text != "Stale text."


@pytest.mark.parametrize("decision", ["approve", "save_edit"])
def test_empty_text_shows_the_form_again(client, db_session, summary, decision):
    response = decide(client, summary, decision, text="  ")
    assert response.status_code == 422
    assert "Summary: this is required." in response.text and "<form" in response.text
    db_session.refresh(summary)
    assert summary.human_reviewed is False


def test_buttons_match_the_state(client, summary):
    page = client.get(f"{QUEUE}/{summary.id}").text
    assert 'value="approve"' in page and 'value="reject"' in page
    decide(client, summary, "reject")
    page = client.get(f"{QUEUE}/{summary.id}").text
    assert 'value="save_edit"' in page
    assert 'value="approve"' not in page and 'value="reject"' not in page


def test_unknown_id_is_an_html_404(client, db_session):
    response = client.get(f"{QUEUE}/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404 and "<html" in response.text
    assert client.get(f"{QUEUE}/not-an-id").status_code == 422
