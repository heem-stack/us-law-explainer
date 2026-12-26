import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.db import engine, get_db
from app.main import app
from app.services import search

# Tests run against the migrated schema in `settings.database_url` (see
# apps/api/README.md for how to stand up a local Postgres+pgvector and run
# `alembic upgrade head` before running pytest). Each test runs inside an
# outer transaction that is rolled back afterward, so tests never pollute
# each other or require re-seeding.


@pytest.fixture(autouse=True)
def forget_places(monkeypatch):
    """Each test makes its own places, so none may see another's."""
    monkeypatch.setattr(search, "PLACES_LAST", -1)


@pytest.fixture()
def db_session():
    connection = engine.connect()
    transaction = connection.begin()
    TestSessionLocal = sessionmaker(bind=connection, autoflush=False, autocommit=False, future=True)
    session: Session = TestSessionLocal()

    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)
