import importlib.util
from pathlib import Path

from app.models import CodeNode, LawCoverage
from tests.factories import make_code_node, make_jurisdiction, make_statute_version, make_summary

PATH = Path(__file__).parents[1] / "alembic/versions/0008_retire_old_copies.py"
spec = importlib.util.spec_from_file_location("migration_0008", PATH)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)


def _run(db):
    db.flush()
    db.connection().exec_driver_sql(migration.UPGRADE)
    db.expire_all()
    return {c for (c,) in db.query(CodeNode.citation)}


def _old_and_new(db, with_new):
    ny = make_jurisdiction(db, level="state", name="New York", abbreviation="NY")
    part = make_code_node(db, ny, node_type="part", citation="NY Penal § P3")
    make_statute_version(db, part)
    for n in ("1", "2"):
        node = make_code_node(db, ny, citation=f"NY Penal § {n}", parent_id=part.id)
        version = make_statute_version(db, node)
        if n == "2":
            make_summary(db, version, human_reviewed=True)
    if with_new:
        make_statute_version(db, make_code_node(db, ny, citation="N.Y. Penal Law § 1", source_identifier="NY:PEN:1"))


def test_the_first_copy_goes_unless_someones_work_hangs_on_it(db_session):
    _old_and_new(db_session, with_new=True)
    kept = _run(db_session)
    assert "NY Penal § 1" not in kept
    assert {"N.Y. Penal Law § 1", "NY Penal § 2", "NY Penal § P3"} <= kept


def test_nothing_goes_when_the_second_copy_is_not_there(db_session):
    _old_and_new(db_session, with_new=False)
    assert {"NY Penal § 1", "NY Penal § 2", "NY Penal § P3"} <= _run(db_session)


def test_empty_old_federal_parts_go_and_titles_are_told_apart(db_session):
    us = make_jurisdiction(db_session)
    old = make_code_node(db_session, us, node_type="title", citation="1 U.S.C.")
    make_code_node(db_session, us, node_type="part", citation="1 CFR Part 1", parent_id=old.id)
    for scope in ("usc", "cfr"):
        title = make_code_node(db_session, us, node_type="title", citation="United States › Title 18",
                               source_identifier=f"{scope}:/title=18")
        make_code_node(db_session, us, node_type="part", citation="United States › Title 18 › Part I",
                       source_identifier=f"{scope}:/title=18/part=I", parent_id=title.id)
    after = _run(db_session)
    assert {"1 U.S.C.", "1 CFR Part 1", "United States › Title 18"}.isdisjoint(after)
    assert {"United States › 18 U.S.C.", "United States › 18 C.F.R.", "United States › Title 18 › Part I"} <= after


def test_hawaii_is_no_longer_called_complete(db_session):
    db_session.query(LawCoverage).filter_by(jurisdiction_code="HI").delete()
    db_session.add(LawCoverage(jurisdiction_code="HI", jurisdiction_name="Hawaii", corpus="statutes", status="complete",
                               loaded_sections=5))
    _run(db_session)
    row = db_session.query(LawCoverage).filter_by(jurisdiction_code="HI", corpus="statutes").one()
    assert row.status == "partial" and "431 (insurance" in row.known_gaps
