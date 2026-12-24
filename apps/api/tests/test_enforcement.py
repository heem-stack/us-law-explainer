"""Proves the hard rule from tech spec §8:

    '/statute/:id must only ever return plain_language_summary rows where
    human_reviewed = true, and case_statute_impact rows where
    verification_status = human_verified.'

These tests build fixtures with BOTH a reviewed/verified row and an
unreviewed/unverified row for the same statute, then assert the API
response contains only the former -- proving the filter is enforced at the
API layer (app/services/statutes.py), not merely assumed to be hidden by
the frontend.
"""

from app.models import CodeNode
from tests.factories import make_code_node, make_impact, make_jurisdiction, make_statute_version, make_summary


def test_unreviewed_plain_language_summary_is_never_returned(client, db_session):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction, citation="18 U.S.C. § 999")
    version = make_statute_version(db_session, node)

    make_summary(
        db_session,
        version,
        summary_text="DRAFT -- not yet reviewed, must never be shown.",
        human_reviewed=False,
    )
    reviewed = make_summary(
        db_session,
        version,
        summary_text="Reviewed and approved summary.",
        human_reviewed=True,
        reviewed_by="editor-1",
    )
    db_session.commit()

    response = client.get(f"/statute/{node.id}")
    assert response.status_code == 200
    body = response.json()

    assert body["plain_language_summary"] is not None
    assert body["plain_language_summary"]["summary_text"] == reviewed.summary_text
    assert body["plain_language_summary"]["summary_text"] != "DRAFT -- not yet reviewed, must never be shown."

    # Belt and suspenders: the draft text must not appear anywhere in the
    # serialized response body.
    assert "DRAFT -- not yet reviewed" not in response.text


def test_statute_with_only_unreviewed_summary_returns_null_summary(client, db_session):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction, citation="18 U.S.C. § 998")
    version = make_statute_version(db_session, node)

    make_summary(db_session, version, summary_text="Unreviewed only.", human_reviewed=False)
    db_session.commit()

    response = client.get(f"/statute/{node.id}")
    assert response.status_code == 200
    assert response.json()["plain_language_summary"] is None


def test_unverified_case_statute_impact_is_never_returned(client, db_session):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction, citation="42 U.S.C. § 777")
    version = make_statute_version(db_session, node)

    make_impact(
        db_session,
        version,
        case_name="Unverified AI Candidate Case",
        verification_status="ai_candidate",
    )
    make_impact(
        db_session,
        version,
        case_name="Human Verified Case",
        verification_status="human_verified",
        reviewed_by="legal-editor-1",
    )
    make_impact(
        db_session,
        version,
        case_name="Rejected Candidate Case",
        verification_status="rejected",
    )
    db_session.commit()

    response = client.get(f"/statute/{node.id}")
    assert response.status_code == 200
    body = response.json()

    case_names = {entry["case_name"] for entry in body["judicial_treatment"]}
    assert case_names == {"Human Verified Case"}
    assert "Unverified AI Candidate Case" not in response.text
    assert "Rejected Candidate Case" not in response.text


def test_statute_with_no_verified_impact_returns_empty_judicial_treatment(client, db_session):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction, citation="42 U.S.C. § 776")
    version = make_statute_version(db_session, node)

    make_impact(db_session, version, verification_status="ai_candidate")
    db_session.commit()

    response = client.get(f"/statute/{node.id}")
    assert response.status_code == 200
    assert response.json()["judicial_treatment"] == []


def test_search_results_never_surface_unreviewed_summary_text(client, db_session):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction, citation="18 U.S.C. § 995")
    version = make_statute_version(
        db_session,
        node,
        raw_text="a very specific unique phrase about jaywalking enforcement for this test",
    )
    make_summary(
        db_session,
        version,
        summary_text="UNREVIEWED SEARCH DRAFT, must not leak into search results.",
        human_reviewed=False,
    )
    db_session.commit()

    response = client.get("/search", params={"q": "jaywalking enforcement"})
    assert response.status_code == 200
    assert "UNREVIEWED SEARCH DRAFT" not in response.text


def test_statute_detail_404s_for_unknown_code_node(client):
    import uuid

    response = client.get(f"/statute/{uuid.uuid4()}")
    assert response.status_code == 404
