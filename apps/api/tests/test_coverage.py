from datetime import date

from app.models import LawCoverage, LawSource


def test_coverage_reports_gaps_as_plainly_as_holdings(client, db_session):
    before = client.get("/coverage").json()
    db_session.add(LawSource(id="t", name="Test edition", publisher="P", is_official=False, url="https://x.test",
                             license="CC BY 4.0", attribution="Credit P", retrieved_on=date(2026, 1, 2)))
    db_session.flush()
    db_session.add_all([
        LawCoverage(jurisdiction_code="ZZ", jurisdiction_name="Zed", corpus="statutes", status="partial",
                    source_id="t", loaded_sections=9, expected_sections=10, known_gaps="1 section missing."),
        LawCoverage(jurisdiction_code="ZZ", jurisdiction_name="Zed", corpus="regulations", status="missing"),
    ])
    db_session.flush()
    body = client.get("/coverage").json()
    assert body["partial"] == before["partial"] + 1 and body["missing"] == before["missing"] + 1
    held = next(i for i in body["items"] if i["jurisdiction_code"] == "ZZ" and i["corpus"] == "statutes")
    assert (held["known_gaps"], held["attribution"], held["source_is_official"]) == ("1 section missing.", "Credit P", False)
