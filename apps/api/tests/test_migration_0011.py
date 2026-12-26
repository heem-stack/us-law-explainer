import importlib.util
from datetime import date
from pathlib import Path

from app.models import CodeNode, StatuteVersion
from tests.factories import make_code_node, make_jurisdiction, make_statute_version, make_summary

PATH = Path(__file__).parents[1] / "alembic/versions/0011_finish_new_york_penal_law.py"
spec = importlib.util.spec_from_file_location("migration_0011", PATH)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)


def _run(db):
    db.flush()
    db.connection().exec_driver_sql(migration.UPGRADE)
    db.expire_all()
    return {c for (c,) in db.query(CodeNode.citation)}


def _leftover(db, text):
    ny = make_jurisdiction(db, level="state", name="New York", abbreviation="NY")
    chapter = make_code_node(db, ny, node_type="chapter", citation="NY Penal § A230")
    make_statute_version(db, chapter)
    old = make_code_node(db, ny, citation="NY Penal § 230.05", parent_id=chapter.id)
    closed = make_statute_version(db, old, raw_text=text, end_date=date(2026, 12, 18))
    make_statute_version(db, make_code_node(db, ny, citation="N.Y. Penal Law § 230.05"), raw_text="A person under eighteen.")
    return closed


def test_a_garbled_first_try_goes_with_its_duplicate(db_session):
    _leftover(db_session, "§ 230.05 Patronizing.\\n  A person under\\neighteen.\\n")
    assert _run(db_session) == {"N.Y. Penal Law § 230.05"}


def test_other_words_or_a_draft_keep_the_duplicate(db_session):
    _leftover(db_session, "A person under fifteen.")
    assert "NY Penal § 230.05" in _run(db_session)


def test_a_draft_keeps_the_duplicate(db_session):
    make_summary(db_session, _leftover(db_session, "A person under eighteen."), human_reviewed=False)
    assert "NY Penal § 230.05" in _run(db_session)


def test_hidden_hyphens_leave_headings(db_session):
    us = make_jurisdiction(db_session)
    a = make_code_node(db_session, us, citation="26 U.S.C. § 3126", heading="Return by governmental em\u00adployer")
    b = make_code_node(db_session, us, citation="Ala. Code § 1", heading="Bingo Games \u00ad Prize Limits")
    _run(db_session)
    assert (a.heading, b.heading) == ("Return by governmental employer", "Bingo Games - Prize Limits")


def test_the_firearm_licence_section_gains_its_new_sentence_once(db_session):
    ny = make_jurisdiction(db_session, level="state", name="New York", abbreviation="NY")
    node = make_code_node(db_session, ny, citation="N.Y. Penal Law § 400.00", source_identifier="NY:PEN:400.00")
    make_statute_version(
        db_session, node,
        raw_text="(b) a minimum of two hours of a live-fire range training course. The applicant shall pass.",
    )
    _run(db_session)
    _run(db_session)
    versions = db_session.query(StatuteVersion).filter_by(code_node_id=node.id).all()
    assert len(versions) == 2
    (now,) = [v for v in versions if v.end_date is None]
    assert now.raw_text.endswith("may be completed while sitting down. The applicant shall pass.")
