"""A citation that matches several CourtListener records: settled by name, or by the editor."""
from datetime import date

import httpx
import pytest

from app.models import CaseStatuteImpact
from app.services import courtlistener
from app.services.courtlistener import lookup_citation, same_case_name, settle_by_name

DAY = date(2021, 6, 23)


def cluster(number, name, filed="2021-06-23"):
    return {"id": number, "case_name": name, "date_filed": filed, "absolute_url": f"/opinion/{number}/x/"}


@pytest.fixture
def records(monkeypatch):
    def answer_with(*clusters):
        def post(url, **_):
            return httpx.Response(200, json=[{"clusters": list(clusters)}], request=httpx.Request("POST", url))
        monkeypatch.setattr(courtlistener.settings, "courtlistener_api_key", "test-key")
        monkeypatch.setattr(courtlistener.httpx, "post", post)
    return answer_with


@pytest.fixture
def case(db_session, add_law):
    row = CaseStatuteImpact(
        statute_version_id=add_law().id, case_name="Collins v. Yellen", case_citation="594 U.S. 220",
        court="Supreme Court of the United States", decision_date=DAY,
        impact_type="struck_down_in_part", verification_status="ai_candidate",
    )
    db_session.add(row)
    db_session.commit()
    return row


@pytest.mark.parametrize(("one", "other", "same"), [
    ("Collins v. Yellen", "Collins v. Yellen, Secretary of the Treasury", True),
    ("Barr v. American Ass'n of Political Consultants, Inc.", "Barr v. American Assn. of Political Consultants", True),
    ("Collins v. Yellen", "Yellen v. Collins", False),
    ("Collins v. Yellen", "Collins v. Virginia", False),
    ("Collins v. Yellen", "In re Collins", False),
    ("Collins v. Yellen", "", False),
    ("Collins v. Yellen", "Collins v. ", False),
])
def test_same_case_name(one, other, same):
    assert same_case_name(one, other) is same


@pytest.mark.parametrize(("clusters", "expected"), [
    ([cluster(1, "Smith v. Jones"), cluster(2, "Collins v. Yellen")], "2"),
    # The same decision held twice.
    ([cluster(1, "Collins v. Yellen"), cluster(2, "Collins v. Yellen")], "1"),
    # Same parties on two days: the day of the decision settles it.
    ([cluster(1, "Collins v. Yellen", "2019-01-01"), cluster(2, "Collins v. Yellen")], "2"),
    ([cluster(1, "Collins v. Yellen", "2019-01-01"), cluster(2, "Collins v. Yellen", "2020-01-01")], None),
    ([cluster(1, "Collins v. Yellen", None), cluster(2, "Collins v. Yellen", None)], None),
    ([cluster(1, "Smith v. Jones"), cluster(2, "Doe v. Roe")], None),
])
def test_settled_by_name(records, clusters, expected):
    records(*clusters)
    result = settle_by_name(lookup_citation("594 U.S. 220"), "Collins v. Yellen", DAY)
    assert result.cluster_id == expected
    assert result.status == ("found" if expected else "ambiguous")


def test_a_record_listed_twice_is_one_match(records):
    records(cluster(7, "Collins v. Yellen"), cluster(7, "Collins v. Yellen"))
    assert lookup_citation("594 U.S. 220").status == "found"


def test_editor_chooses_when_no_name_settles_it(client, db_session, case, records):
    records(cluster(1, "Smith v. Jones"), cluster(2, "FHFA Shareholder Cases"))
    url = f"/review/legal-status/{case.id}"
    page = client.get(url).text
    assert "FHFA Shareholder Cases" in page and 'value="2" form="case-review"' in page

    sent = {"decision": "verify", "explanation": "What it means."}
    for choice in ({}, {"cluster_id": "999"}):
        assert client.post(url, data={**sent, **choice}).status_code == 422
        db_session.refresh(case)
        assert case.verification_status == "ai_candidate" and case.courtlistener_id is None

    client.post(url, data={**sent, "cluster_id": "2"})
    db_session.refresh(case)
    assert case.verification_status == "human_verified" and case.courtlistener_id == "2"
