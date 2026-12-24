"""End-to-end tests for the disparity-loader HTTP endpoints.

tests/test_disparity_validation.py only exercises DemographicAnnotationCreate
directly -- it never caught the code_node_id bug (a plain string reaching a
Uuid-typed SQLAlchemy column caused a 500 on any non-empty value) because
nothing ever POSTed to the real route with a real code_node_id. These tests
go through the actual FastAPI app + DB so that class of bug gets caught here
instead of in production.
"""
import io

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db import get_db
from app.main import app
from app.models import Base, CodeNode, DemographicImpactAnnotation, Jurisdiction


def _make_client(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/t.db", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    db = SessionLocal()
    return TestClient(app, raise_server_exceptions=False), db


VALID_FORM = {
    "dimension": "race",
    "finding_text": "f",
    "source_name": "s",
    "source_url": "https://example.com",
    "source_year": "2023",
    "population_studied": "p",
    "added_by": "a",
}


def test_create_annotation_without_code_node_id(tmp_path):
    client, db = _make_client(tmp_path)
    try:
        resp = client.post("/review/disparity/new", data={**VALID_FORM, "code_node_id": ""})
        assert resp.status_code == 200  # follows the 303 redirect to the list page
        rows = db.execute(select(DemographicImpactAnnotation)).scalars().all()
        assert len(rows) == 1
        assert rows[0].code_node_id is None
    finally:
        app.dependency_overrides.clear()


def test_create_annotation_with_real_code_node_id(tmp_path):
    """Regression test: a real code_node_id used to crash with a 500 because
    the Pydantic schema passed a plain string into a Uuid-typed column."""
    client, db = _make_client(tmp_path)
    try:
        j = Jurisdiction(level="federal", name="US")
        db.add(j)
        db.flush()
        node = CodeNode(jurisdiction_id=j.id, node_type="section", citation="X")
        db.add(node)
        db.commit()
        node_id = str(node.id)

        resp = client.post("/review/disparity/new", data={**VALID_FORM, "code_node_id": node_id})
        assert resp.status_code == 200
        rows = db.execute(select(DemographicImpactAnnotation)).scalars().all()
        assert len(rows) == 1
        assert str(rows[0].code_node_id) == node_id
    finally:
        app.dependency_overrides.clear()


def test_create_annotation_with_malformed_code_node_id_is_422_not_500(tmp_path):
    client, db = _make_client(tmp_path)
    try:
        resp = client.post("/review/disparity/new", data={**VALID_FORM, "code_node_id": "not-a-uuid"})
        assert resp.status_code == 422
        rows = db.execute(select(DemographicImpactAnnotation)).scalars().all()
        assert len(rows) == 0
    finally:
        app.dependency_overrides.clear()


def test_create_annotation_missing_required_field_is_422(tmp_path):
    client, db = _make_client(tmp_path)
    try:
        data = {k: v for k, v in VALID_FORM.items() if k != "population_studied"}
        resp = client.post("/review/disparity/new", data=data)
        assert resp.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_import_valid_yaml_file(tmp_path):
    client, db = _make_client(tmp_path)
    try:
        yaml_content = b"""
entries:
  - dimension: gender
    finding_text: "finding one"
    source_name: "Source One"
    source_url: "https://example.com/one"
    source_year: 2022
    population_studied: "population one"
    added_by: "editor1"
  - dimension: age
    finding_text: "finding two"
    source_name: "Source Two"
    source_url: "https://example.com/two"
    source_year: 2021
    population_studied: "population two"
    added_by: "editor1"
"""
        resp = client.post(
            "/review/disparity/import",
            files={"file": ("entries.yaml", io.BytesIO(yaml_content), "application/x-yaml")},
        )
        assert resp.status_code == 200
        assert resp.json() == {"imported": 2}
        rows = db.execute(select(DemographicImpactAnnotation)).scalars().all()
        assert len(rows) == 2
    finally:
        app.dependency_overrides.clear()


def test_import_one_bad_entry_fails_the_whole_batch(tmp_path):
    client, db = _make_client(tmp_path)
    try:
        yaml_content = b"""
entries:
  - dimension: gender
    finding_text: "finding one"
    source_name: "Source One"
    source_url: "https://example.com/one"
    source_year: 2022
    population_studied: "population one"
    added_by: "editor1"
  - dimension: age
    finding_text: "finding two -- missing source_name"
    source_url: "https://example.com/two"
    source_year: 2021
    population_studied: "population two"
    added_by: "editor1"
"""
        resp = client.post(
            "/review/disparity/import",
            files={"file": ("entries.yaml", io.BytesIO(yaml_content), "application/x-yaml")},
        )
        assert resp.status_code == 422
        # Nothing partially saved -- the first, valid entry must not have landed either.
        rows = db.execute(select(DemographicImpactAnnotation)).scalars().all()
        assert len(rows) == 0
    finally:
        app.dependency_overrides.clear()


def test_import_malformed_yaml_is_422_not_500(tmp_path):
    """Regression test: invalid YAML syntax used to raise an uncaught
    yaml.YAMLError (500) instead of a clean validation error."""
    client, db = _make_client(tmp_path)
    try:
        malformed_yaml = b"entries:\n  - dimension: race\n  finding_text: [unterminated\n"
        resp = client.post(
            "/review/disparity/import",
            files={"file": ("entries.yaml", io.BytesIO(malformed_yaml), "application/x-yaml")},
        )
        assert resp.status_code == 422
        rows = db.execute(select(DemographicImpactAnnotation)).scalars().all()
        assert len(rows) == 0
    finally:
        app.dependency_overrides.clear()


def test_import_malformed_json_is_422_not_500(tmp_path):
    """Regression test: invalid JSON syntax used to raise an uncaught
    json.JSONDecodeError (500) instead of a clean validation error."""
    client, db = _make_client(tmp_path)
    try:
        malformed_json = b'{"entries": [ { "dimension": "race", '  # truncated/invalid JSON
        resp = client.post(
            "/review/disparity/import",
            files={"file": ("entries.json", io.BytesIO(malformed_json), "application/json")},
        )
        assert resp.status_code == 422
        rows = db.execute(select(DemographicImpactAnnotation)).scalars().all()
        assert len(rows) == 0
    finally:
        app.dependency_overrides.clear()


def test_import_non_utf8_file_is_422_not_500(tmp_path):
    """Regression test: a file that isn't valid UTF-8 used to raise an
    uncaught UnicodeDecodeError (500) instead of a clean validation error."""
    client, db = _make_client(tmp_path)
    try:
        non_utf8 = b"\xff\xfe\x00\x01invalid utf-8 bytes \xfe\xff"
        resp = client.post(
            "/review/disparity/import",
            files={"file": ("entries.json", io.BytesIO(non_utf8), "application/json")},
        )
        assert resp.status_code == 422
        rows = db.execute(select(DemographicImpactAnnotation)).scalars().all()
        assert len(rows) == 0
    finally:
        app.dependency_overrides.clear()
