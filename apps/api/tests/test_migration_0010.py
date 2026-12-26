import hashlib
import importlib.util
from datetime import date
from pathlib import Path

from app.models import CodeNode, LawSource, PlainLanguageSummary, StatuteVersion
from tests.factories import make_code_node, make_jurisdiction, make_statute_version, make_summary

PATH = Path(__file__).parents[1] / "alembic/versions/0010_new_york_penal_law_december_2026.py"
spec = importlib.util.spec_from_file_location("migration_0010", PATH)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)

HEADING = "Patronizing a person; second degree"


def _run(db):
    db.flush()
    db.connection().exec_driver_sql(migration.UPGRADE)
    db.expire_all()
    return {c for (c,) in db.query(CodeNode.citation)}


def _pair(db, old_day=date(2026, 12, 18)):
    ny = make_jurisdiction(db, level="state", name="New York", abbreviation="NY")
    chapter = make_code_node(db, ny, node_type="chapter", citation="NY Penal § A230")
    make_statute_version(db, chapter)
    old = make_code_node(db, ny, citation="NY Penal § 230.05", heading=HEADING, parent_id=chapter.id)
    current = make_statute_version(
        db, old, effective_date=old_day,
        raw_text="§ 230.05 Patronizing a person;\n             second degree.\n  A person under\neighteen.\n  It is a felony.\n",
    )
    new = make_code_node(db, ny, citation="N.Y. Penal Law § 230.05", heading=HEADING, source_identifier="NY:PEN:230.05")
    outdated = make_statute_version(db, new, effective_date=date(2016, 1, 22), raw_text="A person under fifteen.")
    return new, current, outdated, make_summary(db, current, human_reviewed=False)


def test_the_current_words_and_their_draft_move_to_the_section_that_stays(db_session):
    new, current, outdated, draft = _pair(db_session)
    new_id, current_id, outdated_id, draft_id = new.id, current.id, outdated.id, draft.id
    assert _run(db_session) == {"N.Y. Penal Law § 230.05"}
    now, before = db_session.get(StatuteVersion, current_id), db_session.get(StatuteVersion, outdated_id)
    assert (now.code_node_id, now.end_date) == (new_id, None)
    assert now.raw_text == "A person under eighteen.\nIt is a felony."
    assert now.source_hash == hashlib.sha256(now.raw_text.encode()).hexdigest()
    assert (before.code_node_id, before.end_date, before.status) == (new_id, date(2026, 12, 18), "amended")
    assert db_session.get(PlainLanguageSummary, draft_id).statute_version_id == current_id


def test_nothing_goes_when_the_old_copy_is_not_the_newer_one(db_session):
    _pair(db_session, old_day=date(2015, 1, 1))
    assert {"NY Penal § 230.05", "NY Penal § A230", "N.Y. Penal Law § 230.05"} == _run(db_session)


def test_a_new_database_is_left_alone(db_session):
    assert _run(db_session) == set()
    assert db_session.query(LawSource).count() == 0
