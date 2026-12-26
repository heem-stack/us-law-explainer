from datetime import date, timedelta

import pytest

from app.models import CaseStatuteImpact
from app.services.courtlistener import CitationLookupResult

NEW = "/review/legal-status/new"
CASE = {
    "citation": "18 usc 1382", "case_name": "United States v. Albertini", "case_citation": "472 U.S. 675",
    "court": "Supreme Court of the United States", "decision_date": "1985-06-28", "impact_type": "upheld",
    "explanation": "The law still stands.", "notes": "Upheld a conviction under this law.",
}


def lookup(status):
    def fake(citation_text, *, timeout=10.0):
        return CitationLookupResult(
            query=citation_text, found=status in {"found", "ambiguous"}, cluster_id="1", case_name="Case",
            absolute_url="/opinion/1/case/", status=status, raw=None,
        )
    return fake


def test_added_case_is_an_unverified_candidate(client, db_session, add_law):
    law = add_law()
    response = client.post(NEW, data=CASE)
    row = db_session.query(CaseStatuteImpact).one()
    assert response.url.path == f"/review/legal-status/{row.id}"
    assert row.verification_status == "ai_candidate" and row.statute_version_id == law.id
    assert row.reviewed_by is None and row.courtlistener_id is None
    assert "Added by hand by editor1" in row.notes
    assert "United States v. Albertini" in client.get("/review/legal-status").text


def test_added_case_still_needs_courtlistener(client, db_session, add_law, monkeypatch):
    add_law()
    client.post(NEW, data=CASE)
    row = db_session.query(CaseStatuteImpact).one()
    url = f"/review/legal-status/{row.id}"
    for status in ("not_found", "ambiguous", "error"):
        monkeypatch.setattr("app.routers.legal_status.lookup_citation", lookup(status))
        response = client.post(url, data={"decision": "verify", "explanation": "What it means.", "notes": "Keep these notes"})
        assert response.status_code == 422
        assert "<form" in response.text and "Keep these notes" in response.text
        db_session.refresh(row)
        assert row.verification_status == "ai_candidate"
    monkeypatch.setattr("app.routers.legal_status.lookup_citation", lookup("found"))
    client.post(url, data={"decision": "verify", "explanation": "What it means."})
    db_session.refresh(row)
    assert row.verification_status == "human_verified" and row.reviewed_by == "editor1"


def test_attaches_to_the_version_in_force(client, db_session, add_law):
    from app.models import StatuteVersion

    old = add_law(end_date=date(2010, 1, 1), status="superseded")
    new = StatuteVersion(code_node_id=old.code_node_id, effective_date=date(2010, 1, 1), status="active",
                         raw_text="New", raw_format="x", source_hash="new")
    db_session.add(new)
    db_session.commit()
    client.post(NEW, data=CASE)
    assert db_session.query(CaseStatuteImpact).one().statute_version_id == new.id


@pytest.mark.parametrize(
    "change,message",
    [
        ({"citation": "99 U.S.C. § 1"}, "No law here has the citation"),
        ({"citation": ""}, "Law: this is required."),
        ({"case_name": " "}, "Case name: this is required."),
        ({"decision_date": "soon"}, "Decision date:"),
        ({"decision_date": (date.today() + timedelta(days=2)).isoformat()}, "cannot be in the future"),
        ({"impact_type": "bogus"}, "What the court did:"),
    ],
)
def test_mistakes_keep_what_was_typed(client, db_session, add_law, change, message):
    add_law()
    response = client.post(NEW, data={**CASE, **change})
    assert response.status_code == 422 and message in response.text
    assert "472 U.S. 675" in response.text and "Upheld a conviction" in response.text
    assert db_session.query(CaseStatuteImpact).count() == 0


def test_same_case_twice_points_to_the_first(client, db_session, add_law):
    add_law()
    client.post(NEW, data=CASE)
    response = client.post(NEW, data=CASE)
    row = db_session.query(CaseStatuteImpact).one()
    assert response.status_code == 422 and f"/review/legal-status/{row.id}" in response.text


def test_decided_cases_need_reopening(client, db_session, add_law, monkeypatch):
    add_law()
    client.post(NEW, data=CASE)
    row = db_session.query(CaseStatuteImpact).one()
    url = f"/review/legal-status/{row.id}"
    monkeypatch.setattr("app.routers.legal_status.lookup_citation", lookup("found"))

    client.post(url, data={"decision": "reject"})
    assert str(row.id) not in client.get("/review/legal-status").text
    assert str(row.id) in client.get("/review/legal-status?show=rejected").text
    assert client.post(url, data={"decision": "verify", "explanation": "What it means."}).status_code == 409
    db_session.refresh(row)
    assert row.verification_status == "rejected"

    client.post(url, data={"decision": "reopen"})
    db_session.refresh(row)
    assert (row.verification_status, row.reviewed_by, row.reviewed_at) == ("ai_candidate", None, None)
    client.post(url, data={"decision": "verify", "explanation": "What it means."})
    client.post(url, data={"decision": "reject"})  # withdrawing a published case
    db_session.refresh(row)
    assert row.verification_status == "rejected"


def test_a_ruling_is_not_published_without_words_for_readers(client, db_session, add_law, monkeypatch):
    monkeypatch.setattr("app.routers.legal_status.lookup_citation", lookup("found"))
    add_law()
    url = client.post(NEW, data=CASE).url.path
    assert client.post(url, data={"decision": "verify", "explanation": " "}).status_code == 422
    row = db_session.query(CaseStatuteImpact).one()
    assert row.verification_status == "ai_candidate"
    client.post(url, data={"decision": "verify", "explanation": "Only part (b) was struck down."})
    db_session.refresh(row)
    assert (row.verification_status, row.explanation) == ("human_verified", "Only part (b) was struck down.")
