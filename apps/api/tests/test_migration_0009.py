import importlib.util
from pathlib import Path

from app.models import CodeNode
from tests.factories import make_code_node, make_jurisdiction, make_statute_version, make_summary

PATH = Path(__file__).parents[1] / "alembic/versions/0009_retire_old_copies_by_citation.py"
spec = importlib.util.spec_from_file_location("migration_0009", PATH)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)


def _run(db):
    db.flush()
    db.connection().exec_driver_sql(migration.UPGRADE)
    db.expire_all()
    return {c for (c,) in db.query(CodeNode.citation)}


def _section(db, place, citation, key, parent=None):
    node = make_code_node(db, place, citation=citation, source_identifier=key, parent_id=parent and parent.id)
    return make_statute_version(db, node)


def test_old_copies_go_even_when_they_carry_a_key(db_session):
    ny = make_jurisdiction(db_session, level="state", name="New York", abbreviation="NY")
    part = make_code_node(db_session, ny, node_type="part", citation="NY Penal § P3", source_identifier="old:P3")
    make_statute_version(db_session, part)
    _section(db_session, ny, "NY Penal § 1", "old:1", part)
    _section(db_session, ny, "N.Y. Penal Law § 1", "NY:PEN:1")
    us = make_jurisdiction(db_session)
    old = make_code_node(db_session, us, node_type="part", citation="1 CFR Part 1")
    _section(db_session, us, "1 CFR 1.1", None, old)
    _section(db_session, us, "1 C.F.R. § 1.1", "cfr:1.1")
    kept = _run(db_session)
    assert {"NY Penal § 1", "NY Penal § P3", "1 CFR Part 1", "1 CFR 1.1"}.isdisjoint(kept)
    assert {"N.Y. Penal Law § 1", "1 C.F.R. § 1.1"} <= kept


def test_a_section_stays_without_its_double_or_with_work_on_it(db_session):
    ny = make_jurisdiction(db_session, level="state", name="New York", abbreviation="NY")
    part = make_code_node(db_session, ny, node_type="part", citation="NY Penal § P3")
    _section(db_session, ny, "NY Penal § 1", "old:1", part)
    make_summary(db_session, _section(db_session, ny, "NY Penal § 2", "old:2", part), human_reviewed=True)
    _section(db_session, ny, "N.Y. Penal Law § 2", "NY:PEN:2")
    assert {"NY Penal § 1", "NY Penal § 2", "NY Penal § P3"} <= _run(db_session)
