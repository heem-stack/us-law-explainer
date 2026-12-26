import os

# Set before app.config is imported, so a developer's own .env cannot point the
# tests at a real database or a real model.
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
for name in ("REVIEW_USERS", "DRAFT_MODEL_URL", "COURTLISTENER_API_KEY", "DRAFT_MODEL"):
    os.environ[name] = ""
os.environ["LANGSMITH_TRACING"] = "false"

from datetime import date  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.auth import wrong_logins  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, CodeNode, Jurisdiction, StatuteVersion  # noqa: E402


@pytest.fixture()
def db_session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/test.db", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    make_session = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

    def override_get_db():
        db = make_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    session = make_session()
    yield session
    session.close()
    app.dependency_overrides.clear()


@pytest.fixture()
def client(monkeypatch):
    """Logged in as editor1. Use client.auth = (...) to switch accounts."""
    monkeypatch.setattr(settings, "review_users", "editor1:pw-one,editor2:pw-two,editor3:pw-three")
    wrong_logins._seen.clear()
    test_client = TestClient(app)
    test_client.auth = ("editor1", "pw-one")
    return test_client


@pytest.fixture()
def add_law(db_session):
    jurisdictions = {}

    def add(citation="18 U.S.C. § 1382", heading="Entering military property", state="United States", **version):
        if state not in jurisdictions:
            jurisdictions[state] = Jurisdiction(level="federal" if state == "United States" else "state", name=state)
            db_session.add(jurisdictions[state])
            db_session.flush()
        node = CodeNode(
            jurisdiction_id=jurisdictions[state].id, node_type="section", citation=citation, heading=heading
        )
        db_session.add(node)
        db_session.flush()
        fields = {
            "effective_date": date(2000, 1, 1), "status": "active", "raw_text": "Whoever enters shall be fined.",
            "raw_format": "uslm_xml", "source_hash": citation, **version,
        }
        statute = StatuteVersion(code_node_id=node.id, **fields)
        db_session.add(statute)
        db_session.commit()
        return statute

    return add
