import hashlib
import importlib.util
import json
from pathlib import Path

from app.services.statutes import get_reviewed_summary
from tests.factories import make_code_node, make_jurisdiction, make_statute_version, make_summary

PATH = Path(__file__).parents[1] / "alembic/versions/0012_publish_fifty_reviewed_summaries.py"
spec = importlib.util.spec_from_file_location("migration_0012", PATH)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)

LAW = "(a) A landlord must return the deposit.\n(b) Within 30 days."
ROW = {
    "citation": "Test Code § 1",
    "law_md5": hashlib.md5(LAW.replace("\n", " ").encode()).hexdigest(),
    "grade": 7.5,
    "text": "A landlord must return the deposit within 30 days.",
}


def _shown(db, law, draft=None):
    version = make_statute_version(db, make_code_node(db, make_jurisdiction(db)), raw_text=law)
    if draft:
        make_summary(db, version, **draft)
    migration.publish(db.connection(), [ROW])
    db.expire_all()
    summary = get_reviewed_summary(db, version.id)
    return summary and summary.summary_text


def test_the_law_it_was_checked_against_gets_the_summary(db_session):
    assert _shown(db_session, LAW) == ROW["text"]


def test_spacing_does_not_matter(db_session):
    assert _shown(db_session, LAW.replace("\n", "\n\n ") + "\n") == ROW["text"]


def test_a_law_that_has_changed_gets_none(db_session):
    assert _shown(db_session, LAW.replace("30", "45")) is None


def test_a_reviewed_summary_is_kept(db_session):
    assert _shown(db_session, LAW, {"human_reviewed": True, "summary_text": "Ours."}) == "Ours."


def test_all_fifty_are_there_once():
    rows = json.loads(migration.SUMMARIES.read_text("utf-8"))
    assert len(rows) == len({r["citation"] for r in rows}) == 50
    assert all(r["text"].strip() and len(r["law_md5"]) == 32 for r in rows)
