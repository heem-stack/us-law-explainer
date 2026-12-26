import re
from datetime import date

import pytest

from app.config import settings
from app.models import PlainLanguageSummary
from app.services.llm_drafting import Draft, DraftingError

LIST = "/review/missing-summaries"


@pytest.fixture()
def with_model(monkeypatch):
    monkeypatch.setattr(settings, "draft_model_url", "http://model.test/v1")
    monkeypatch.setattr(settings, "draft_model", "some-model")


def fake_draft(monkeypatch, result):
    calls = []

    def draft(statute_text, *, citation, heading):
        calls.append((statute_text, citation))
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr("app.routers.missing_summaries.draft_plain_language_summary", draft)
    return calls


def test_lists_only_laws_that_need_a_summary(client, db_session, add_law):
    bare, waiting, approved, rejected = (add_law(f"1 U.S.C. § {n}") for n in (1, 2, 3, 4))
    add_law("1 U.S.C. § 5", end_date=date(2020, 1, 1), status="repealed")
    db_session.add_all([
        PlainLanguageSummary(statute_version_id=waiting.id, summary_text="t", model_used="m"),
        PlainLanguageSummary(statute_version_id=approved.id, summary_text="t", model_used="m",
                             human_reviewed=True, reviewed_at=date(2024, 1, 1)),
        PlainLanguageSummary(statute_version_id=rejected.id, summary_text="t", model_used="m",
                             reviewed_at=date(2024, 1, 1)),
    ])
    db_session.commit()
    page = client.get(LIST).text
    assert str(bare.id) in page and str(rejected.id) in page
    assert str(waiting.id) not in page and str(approved.id) not in page
    assert "1 U.S.C. § 5" not in page


@pytest.mark.parametrize("search", ["", "1 U.S.C."])
def test_pages_cover_every_law_once(client, add_law, search):
    expected = {str(add_law(f"1 U.S.C. § {n:03}").id) for n in range(60)}
    seen, url = [], f"{LIST}?q={search}"
    for _ in range(5):
        page = client.get(url).text
        seen += re.findall(rf'{LIST}/([0-9a-f-]{{36}})"', page)
        following = re.search(r'href="([^"]*after=[^"]*)"', page)
        if not following:
            break
        url = following.group(1).replace("&amp;", "&")
    assert len(seen) == 60 and set(seen) == expected


def test_search_by_citation_prefix_and_heading(client, add_law):
    trespass = add_law("18 U.S.C. § 1382", "Entering military property")
    other = add_law("42 U.S.C. § 1983", "Civil action for deprivation of rights")
    for query in ("18 U.S.C.", "18 usc 1382", "18 U.S.C. §1382", "military"):
        page = client.get(LIST, params={"q": query}).text
        assert str(trespass.id) in page and str(other.id) not in page, query
    page = client.get(LIST, params={"q": "%"}).text
    assert str(trespass.id) not in page and "No laws" in page


def test_hand_written_summary_goes_to_the_review_queue(client, db_session, add_law):
    law = add_law()
    response = client.post(f"{LIST}/{law.id}/write", data={"summary_text": "You may not enter."})
    row = db_session.query(PlainLanguageSummary).one()
    assert response.url.path == f"/review/plain-language/{row.id}"
    assert row.human_reviewed is False and row.reviewed_at is None and row.reading_grade_level is not None
    # model_used is returned by the public API, so it must not name the editor.
    assert row.model_used == "hand-written"
    assert "editor1" in response.text
    assert str(row.id) in client.get("/review/plain-language").text
    assert str(law.id) not in client.get(LIST).text


def test_empty_hand_written_summary_is_refused(client, db_session, add_law):
    response = client.post(f"{LIST}/{add_law().id}/write", data={"summary_text": " "})
    assert response.status_code == 422 and "Summary: this is required." in response.text
    assert db_session.query(PlainLanguageSummary).count() == 0


def test_draft_button_only_with_a_model(client, add_law, monkeypatch):
    law = add_law()
    assert "Draft with AI" not in client.get(f"{LIST}/{law.id}").text
    monkeypatch.setattr(settings, "draft_model_url", "http://model.test/v1")
    monkeypatch.setattr(settings, "draft_model", "some-model")
    assert "Draft with AI" in client.get(f"{LIST}/{law.id}").text


def test_ai_draft_is_never_published_directly(client, db_session, add_law, monkeypatch, with_model):
    law = add_law()
    calls = fake_draft(monkeypatch, Draft(text="Do not go on a base.", model="some-model"))
    response = client.post(f"{LIST}/{law.id}/draft")
    row = db_session.query(PlainLanguageSummary).one()
    assert response.url.path == f"/review/plain-language/{row.id}"
    assert (row.human_reviewed, row.reviewed_at, row.model_used) == (False, None, "some-model")
    assert calls == [("Whoever enters shall be fined.", "18 U.S.C. § 1382")]


def test_draft_failure_is_shown_and_saves_nothing(client, db_session, add_law, monkeypatch, with_model):
    fake_draft(monkeypatch, DraftingError("The AI service is busy."))
    response = client.post(f"{LIST}/{add_law().id}/draft", data={"summary_text": "My own words"})
    assert response.status_code == 502
    assert "The AI service is busy." in response.text and "My own words" in response.text
    assert db_session.query(PlainLanguageSummary).count() == 0


@pytest.mark.parametrize("action", ["write", "draft"])
def test_second_summary_is_not_created_while_one_is_waiting(
    client, db_session, add_law, monkeypatch, with_model, action
):
    law = add_law()
    db_session.add(PlainLanguageSummary(statute_version_id=law.id, summary_text="t", model_used="m"))
    db_session.commit()
    calls = fake_draft(monkeypatch, Draft(text="x", model="m"))
    response = client.post(f"{LIST}/{law.id}/{action}", data={"summary_text": "Mine"})
    assert response.status_code == 409 and "already has a summary" in response.text
    assert calls == [] and db_session.query(PlainLanguageSummary).count() == 1


def test_unknown_law_is_404(client, db_session):
    assert client.get(f"{LIST}/00000000-0000-0000-0000-000000000000").status_code == 404
