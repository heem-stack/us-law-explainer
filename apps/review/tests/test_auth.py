import time

import pytest
from fastapi.testclient import TestClient

from app.auth import LOCAL_REVIEWER, MAX_WRONG, WAIT_SECONDS, AuthConfigurationError, check_configuration, parse_users
from app.config import Settings, settings
from app.main import app
from app.models import DemographicImpactAnnotation, PlainLanguageSummary

POSTGRES = "postgresql+psycopg2://localhost/law"
PAGES = [
    "/", "/review/plain-language", "/review/missing-summaries", "/review/legal-status", "/review/legal-status/new",
    "/review/disparity", "/review/disparity/new", "/docs", "/openapi.json", "/no-such-page",
]


@pytest.mark.parametrize("path", PAGES)
def test_every_page_needs_a_login(client, db_session, path):
    client.auth = None
    response = client.get(path, follow_redirects=False)
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Basic")


def test_healthz_is_open(client):
    client.auth = None
    assert client.get("/healthz").json() == {"status": "ok"}


@pytest.mark.parametrize("auth", [("editor1", "wrong"), ("nobody", "pw-one"), ("editor1", "pw-two"), ("", "")])
def test_wrong_credentials_are_refused(client, db_session, auth):
    client.auth = auth
    assert client.get("/review/plain-language").status_code == 401


@pytest.mark.parametrize("header", ["Basic !!!", "Basic /w==", "Bearer abc", "Basic", "Basic bm9jb2xvbg=="])
def test_malformed_login_header_is_401_not_500(client, header):
    client.auth = None
    assert client.get("/review/plain-language", headers={"Authorization": header}).status_code == 401


def test_shared_database_without_users_refuses_to_start():
    with pytest.raises(AuthConfigurationError):
        check_configuration(Settings(database_url=POSTGRES, review_users=""))
    check_configuration(Settings(database_url=POSTGRES, review_users="a:" + "b" * 16))
    check_configuration(Settings(database_url="sqlite:///x.db", review_users=""))


def test_shared_database_without_users_serves_nothing(monkeypatch, db_session):
    monkeypatch.setattr(settings, "database_url", POSTGRES)
    assert TestClient(app).get("/review/plain-language").status_code == 503


@pytest.mark.parametrize("raw", ["justaname", "name:", ":secretpw", "a:secretpw,a:other"])
def test_malformed_users_are_rejected_without_leaking_the_password(raw):
    with pytest.raises(AuthConfigurationError) as caught:
        parse_users(raw)
    assert "secretpw" not in str(caught.value)


def test_password_may_contain_a_colon():
    assert parse_users(" ann:a:b , bob:c ") == {"ann": "a:b", "bob": "c"}


def test_reviewer_is_the_login_not_a_form_field(client, db_session, add_law):
    summary = PlainLanguageSummary(statute_version_id=add_law().id, summary_text="Text.", model_used="m")
    db_session.add(summary)
    db_session.commit()
    client.post(
        f"/review/plain-language/{summary.id}",
        data={"summary_text": "Text.", "decision": "approve", "reviewed_by": "someone else"},
    )
    db_session.refresh(summary)
    assert summary.reviewed_by == "editor1"


def test_local_sqlite_runs_without_a_login(db_session):
    TestClient(app).post(
        "/review/disparity/new",
        data={
            "dimension": "race", "finding_text": "f", "source_name": "s", "source_url": "https://example.com",
            "source_year": "2023", "population_studied": "p",
        },
    )
    assert db_session.query(DemographicImpactAnnotation).one().added_by == LOCAL_REVIEWER


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://evil.example"}, {"Origin": "null"}, {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"}, {"Origin": "http://testserver", "Sec-Fetch-Site": "cross-site"},
    ],
)
def test_cross_origin_posts_are_refused(client, db_session, add_law, headers):
    summary = PlainLanguageSummary(statute_version_id=add_law().id, summary_text="Text.", model_used="m")
    db_session.add(summary)
    db_session.commit()
    response = client.post(
        f"/review/plain-language/{summary.id}", data={"summary_text": "x", "decision": "approve"}, headers=headers
    )
    assert response.status_code == 403
    db_session.refresh(summary)
    assert summary.human_reviewed is False


def test_same_origin_post_is_accepted(client, db_session, add_law):
    summary = PlainLanguageSummary(statute_version_id=add_law().id, summary_text="Text.", model_used="m")
    db_session.add(summary)
    db_session.commit()
    client.post(
        f"/review/plain-language/{summary.id}",
        data={"summary_text": "x", "decision": "approve"},
        headers={"Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"},
    )
    db_session.refresh(summary)
    assert summary.human_reviewed is True


def test_shared_database_refuses_a_short_password_without_showing_it():
    with pytest.raises(AuthConfigurationError) as caught:
        check_configuration(Settings(database_url=POSTGRES, review_users=f"ann:{'x' * 16},bob:secretpw"))
    assert "bob" in str(caught.value) and "ann" not in str(caught.value) and "secretpw" not in str(caught.value)


def test_an_address_that_keeps_guessing_has_to_wait(client, db_session, monkeypatch):
    guesser, page = {"X-Real-IP": "203.0.113.9"}, "/review/plain-language"
    for _ in range(MAX_WRONG):
        assert client.get(page, auth=("editor1", "wrong"), headers=guesser).status_code == 401
    assert client.get(page, headers=guesser).status_code == 429  # even with the right password
    assert client.get(page).status_code == 200  # everyone else carries on

    now = time.monotonic()
    monkeypatch.setattr("app.auth.time.monotonic", lambda: now + WAIT_SECONDS + 1)
    assert client.get(page, headers=guesser).status_code == 200


def test_opening_the_page_without_a_login_is_not_a_guess(client, db_session):
    client.auth = None
    for _ in range(MAX_WRONG + 1):
        assert client.get("/review/plain-language").status_code == 401
    assert client.get("/review/plain-language", auth=("editor1", "pw-one")).status_code == 200


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg", "postgresql+psycopg2"])
def test_any_form_of_the_database_address_works(scheme):
    url = Settings(database_url=f"{scheme}://u:p@host/db?sslmode=require").database_url
    assert url == "postgresql+psycopg2://u:p@host/db?sslmode=require"
