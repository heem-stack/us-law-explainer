"""Tests for the actual legal-risk control plane: the hard gates that keep an
unreviewed AI claim from ever reaching human_reviewed=True or
verification_status='human_verified' through any path other than the explicit
human-review action in the relevant router.
"""
from datetime import date

from app.models import CaseStatuteImpact, CodeNode, Jurisdiction, PlainLanguageSummary, StatuteVersion
from app.services import courtlistener as courtlistener_module

ACCOUNTS = {"editor1": "pw-one", "editor2": "pw-two", "editor3": "pw-three"}


def _seed_statute(db_session):
    j = Jurisdiction(level="federal", name="United States")
    db_session.add(j)
    db_session.flush()
    node = CodeNode(jurisdiction_id=j.id, node_type="section", citation="18 U.S.C. § 1001")
    db_session.add(node)
    db_session.flush()
    statute = StatuteVersion(
        code_node_id=node.id,
        effective_date=date(2000, 1, 1),
        status="active",
        raw_text="Some statute text.",
        raw_format="uslm_xml",
        source_hash="h1",
    )
    db_session.add(statute)
    db_session.commit()
    return statute


def test_unreviewed_summary_cannot_become_reviewed_except_via_approve(db_session, client):
    statute = _seed_statute(db_session)
    summary = PlainLanguageSummary(
        statute_version_id=statute.id,
        summary_text="A draft summary.",
        model_used="test-model",
        human_reviewed=False,
    )
    db_session.add(summary)
    db_session.commit()
    summary_id = summary.id

    # Queue only ever lists unreviewed rows.
    resp = client.get("/review/plain-language")
    assert resp.status_code == 200
    assert "test-model" in resp.text

    # "save_edit" must never flip human_reviewed.
    client.post(
        f"/review/plain-language/{summary_id}",
        data={"summary_text": "Edited text.", "decision": "save_edit"},
        auth=("editor1", ACCOUNTS["editor1"]),
    )
    db_session.expire_all()
    refreshed = db_session.get(PlainLanguageSummary, summary_id)
    assert refreshed.human_reviewed is False

    # "reject" must never flip human_reviewed either.
    client.post(
        f"/review/plain-language/{summary_id}",
        data={"summary_text": "Edited text.", "decision": "reject"},
        auth=("editor1", ACCOUNTS["editor1"]),
    )
    db_session.expire_all()
    refreshed = db_session.get(PlainLanguageSummary, summary_id)
    assert refreshed.human_reviewed is False

    # A rejected draft cannot be approved from a stale page: it has to be reopened first.
    stale = client.post(
        f"/review/plain-language/{summary_id}", data={"summary_text": "Edited text.", "decision": "approve"}
    )
    assert stale.status_code == 409
    db_session.expire_all()
    assert db_session.get(PlainLanguageSummary, summary_id).human_reviewed is False
    client.post(f"/review/plain-language/{summary_id}", data={"summary_text": "Edited.", "decision": "save_edit"})

    # Only "approve" flips it, and it records the logged-in reviewer.
    client.post(
        f"/review/plain-language/{summary_id}",
        data={"summary_text": "Final approved text.", "decision": "approve"},
        auth=("editor1", ACCOUNTS["editor1"]),
    )
    db_session.expire_all()
    refreshed = db_session.get(PlainLanguageSummary, summary_id)
    assert refreshed.human_reviewed is True
    assert refreshed.reviewed_by == "editor1"

    # Approved rows drop out of the unreviewed queue.
    resp = client.get("/review/plain-language")
    assert "Nothing waiting for review" in resp.text


def test_case_statute_impact_cannot_be_verified_without_citation_confirmation(
    db_session, client, monkeypatch
):
    statute = _seed_statute(db_session)
    impact = CaseStatuteImpact(
        statute_version_id=statute.id,
        case_name="Doe v. Roe",
        case_citation="000 U.S. 000",
        court="Supreme Court of the United States",
        decision_date=date(2020, 1, 1),
        impact_type="struck_down_in_part",
        verification_status="ai_candidate",
    )
    db_session.add(impact)
    db_session.commit()
    impact_id = impact.id

    # No COURTLISTENER_API_TOKEN configured in test settings -> must refuse to verify.
    resp = client.post(
        f"/review/legal-status/{impact_id}",
        data={"decision": "verify", "explanation": "What it means.", "notes": ""},
        auth=("editor1", ACCOUNTS["editor1"]),
    )
    assert resp.status_code == 422
    db_session.expire_all()
    refreshed = db_session.get(CaseStatuteImpact, impact_id)
    assert refreshed.verification_status == "ai_candidate"

    # Even with a token configured, a citation CourtListener cannot confirm must
    # also refuse to verify -- citation existence is a precondition, not optional.
    from app.services.courtlistener import CitationLookupResult

    def fake_lookup_not_found(citation_text, *, timeout=10.0):
        return CitationLookupResult(
            query=citation_text, found=False, cluster_id=None, case_name=None,
            absolute_url=None, status="not_found", raw=None,
        )

    monkeypatch.setattr(courtlistener_module, "lookup_citation", fake_lookup_not_found)
    monkeypatch.setattr("app.routers.legal_status.lookup_citation", fake_lookup_not_found)

    resp = client.post(
        f"/review/legal-status/{impact_id}",
        data={"decision": "verify", "explanation": "What it means.", "notes": ""},
        auth=("editor1", ACCOUNTS["editor1"]),
    )
    assert resp.status_code == 422
    db_session.expire_all()
    refreshed = db_session.get(CaseStatuteImpact, impact_id)
    assert refreshed.verification_status == "ai_candidate"

    # Only once CourtListener confirms the case exists AND a human submits "verify"
    # does verification_status become human_verified.
    def fake_lookup_found(citation_text, *, timeout=10.0):
        return CitationLookupResult(
            query=citation_text, found=True, cluster_id="12345", case_name="Doe v. Roe",
            absolute_url="/opinion/12345/doe-v-roe/", status="found", raw=None,
        )

    monkeypatch.setattr("app.routers.legal_status.lookup_citation", fake_lookup_found)

    resp = client.post(
        f"/review/legal-status/{impact_id}",
        data={"decision": "verify", "explanation": "What it means.", "notes": "Confirmed holding matches."},
        auth=("editor1", ACCOUNTS["editor1"]),
    )
    assert resp.status_code in (200, 303)
    db_session.expire_all()
    refreshed = db_session.get(CaseStatuteImpact, impact_id)
    assert refreshed.verification_status == "human_verified"
    assert refreshed.reviewed_by == "editor1"
    assert refreshed.courtlistener_id == "12345"


def test_bogus_decision_value_is_422_and_leaves_state_unchanged(db_session, client):
    """Regression test: an invalid `decision` form value used to raise an
    uncaught pydantic.ValidationError (500), rather than a clean 422 -- not a
    gate bypass (nothing was ever written before the crash), but confirm both
    things explicitly: the field stays unchanged AND the error is handled."""
    statute = _seed_statute(db_session)
    summary = PlainLanguageSummary(
        statute_version_id=statute.id, summary_text="text", model_used="m", human_reviewed=False
    )
    impact = CaseStatuteImpact(
        statute_version_id=statute.id, case_name="n", case_citation="c", court="c",
        decision_date=date(2020, 1, 1), impact_type="upheld", verification_status="ai_candidate",
    )
    db_session.add_all([summary, impact])
    db_session.commit()
    summary_id, impact_id = summary.id, impact.id

    resp1 = client.post(
        f"/review/plain-language/{summary_id}",
        data={"summary_text": "x", "decision": "bogus"},
    )
    assert resp1.status_code == 422
    db_session.expire_all()
    assert db_session.get(PlainLanguageSummary, summary_id).human_reviewed is False

    resp2 = client.post(
        f"/review/legal-status/{impact_id}",
        data={"decision": "bogus"},
    )
    assert resp2.status_code == 422
    db_session.expire_all()
    assert db_session.get(CaseStatuteImpact, impact_id).verification_status == "ai_candidate"


def test_approve_persists_reading_grade_level(db_session, client):
    """reading_grade_level is computed live on every page view but was never
    written back -- confirm approval now persists the score for the text
    actually being saved."""
    statute = _seed_statute(db_session)
    summary = PlainLanguageSummary(
        statute_version_id=statute.id, summary_text="placeholder", model_used="m", human_reviewed=False
    )
    db_session.add(summary)
    db_session.commit()
    summary_id = summary.id

    client.post(
        f"/review/plain-language/{summary_id}",
        data={"summary_text": "The cat sat. It was red.", "decision": "approve"},
        auth=("editor1", ACCOUNTS["editor1"]),
    )
    db_session.expire_all()
    refreshed = db_session.get(PlainLanguageSummary, summary_id)
    assert refreshed.reading_grade_level is not None


def test_editing_an_approved_summary_resets_human_reviewed_to_false(db_session, client):
    """Regression test for a Codex-cross-check finding: save_edit (and reject)
    on an ALREADY-approved summary used to leave human_reviewed=True while
    silently swapping in new, never-reviewed text underneath it -- an
    approval that no longer describes the row it's attached to. Any edit to
    an approved row must force it back into the unreviewed queue."""
    statute = _seed_statute(db_session)
    summary = PlainLanguageSummary(
        statute_version_id=statute.id, summary_text="original approved text.",
        model_used="m", human_reviewed=False,
    )
    db_session.add(summary)
    db_session.commit()
    summary_id = summary.id

    # Approve it first.
    client.post(
        f"/review/plain-language/{summary_id}",
        data={"summary_text": "Original approved text.", "decision": "approve"},
        auth=("editor1", ACCOUNTS["editor1"]),
    )
    db_session.expire_all()
    assert db_session.get(PlainLanguageSummary, summary_id).human_reviewed is True

    # Now edit the already-approved row via save_edit -- must drop back to unreviewed.
    client.post(
        f"/review/plain-language/{summary_id}",
        data={"summary_text": "A completely different, unreviewed sentence.", "decision": "save_edit"},
        auth=("editor2", ACCOUNTS["editor2"]),
    )
    db_session.expire_all()
    refreshed = db_session.get(PlainLanguageSummary, summary_id)
    assert refreshed.human_reviewed is False
    assert refreshed.summary_text == "A completely different, unreviewed sentence."

    # It must also be back in the unreviewed queue (the queue table doesn't
    # render summary_text, only citation/grade/model, so check the count).
    resp = client.get("/review/plain-language")
    assert "1 draft(s) awaiting human review" in resp.text

    # Re-approve after the fresh edit -> human_reviewed flips back to true.
    client.post(
        f"/review/plain-language/{summary_id}",
        data={"summary_text": "A completely different, unreviewed sentence.", "decision": "approve"},
        auth=("editor2", ACCOUNTS["editor2"]),
    )
    db_session.expire_all()
    assert db_session.get(PlainLanguageSummary, summary_id).human_reviewed is True

    # And reject on an already-approved row must also un-approve it.
    client.post(
        f"/review/plain-language/{summary_id}",
        data={"summary_text": "Edited again.", "decision": "reject"},
        auth=("editor3", ACCOUNTS["editor3"]),
    )
    db_session.expire_all()
    assert db_session.get(PlainLanguageSummary, summary_id).human_reviewed is False


def test_ambiguous_citation_match_also_blocks_verification(db_session, client, monkeypatch):
    """Regression test for a Codex-cross-check finding: lookup_citation()
    returns found=True even for status="ambiguous" (multiple matches), and
    the verify gate originally only checked `found`, not `status` -- so an
    ambiguous match (silently resolved to whichever result came first) could
    be marked human_verified exactly like an unambiguous one. Ambiguous must
    block the same as not-found."""
    statute = _seed_statute(db_session)
    impact = CaseStatuteImpact(
        statute_version_id=statute.id,
        case_name="Doe v. Roe",
        case_citation="1 U.S. 1",
        court="Supreme Court of the United States",
        decision_date=date(2020, 1, 1),
        impact_type="upheld",
        verification_status="ai_candidate",
    )
    db_session.add(impact)
    db_session.commit()
    impact_id = impact.id

    from app.services.courtlistener import CitationLookupResult

    def fake_lookup_ambiguous(citation_text, *, timeout=10.0):
        return CitationLookupResult(
            query=citation_text, found=True, cluster_id="111", case_name="Doe v. Roe (first match)",
            absolute_url="/opinion/111/doe-v-roe/", status="ambiguous", raw=None,
        )

    monkeypatch.setattr("app.routers.legal_status.lookup_citation", fake_lookup_ambiguous)

    resp = client.post(
        f"/review/legal-status/{impact_id}",
        data={"decision": "verify", "explanation": "What it means.", "notes": ""},
        auth=("editor1", ACCOUNTS["editor1"]),
    )
    assert resp.status_code == 422
    db_session.expire_all()
    refreshed = db_session.get(CaseStatuteImpact, impact_id)
    assert refreshed.verification_status == "ai_candidate"
    assert refreshed.courtlistener_id is None


def test_reject_sets_rejected_not_human_verified(db_session, client, monkeypatch):
    statute = _seed_statute(db_session)
    impact = CaseStatuteImpact(
        statute_version_id=statute.id,
        case_name="Fake v. Case",
        case_citation="999 U.S. 999",
        court="Supreme Court of the United States",
        decision_date=date(2021, 1, 1),
        impact_type="upheld",
        verification_status="ai_candidate",
    )
    db_session.add(impact)
    db_session.commit()
    impact_id = impact.id

    client.post(
        f"/review/legal-status/{impact_id}",
        data={"decision": "reject", "notes": "Citation does not exist."},
        auth=("editor1", ACCOUNTS["editor1"]),
    )
    db_session.expire_all()
    refreshed = db_session.get(CaseStatuteImpact, impact_id)
    assert refreshed.verification_status == "rejected"
