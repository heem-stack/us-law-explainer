import importlib.util
import json
from pathlib import Path

from app.services.statutes import get_verified_judicial_treatment
from tests.factories import make_code_node, make_jurisdiction, make_statute_version

PATH = Path(__file__).parents[1] / "alembic/versions/0013_publish_court_rulings.py"
spec = importlib.util.spec_from_file_location("migration_0013", PATH)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)

RULING = {
    "case_name": "A v. B", "case_citation": "1 U.S. 1", "decision_date": "2001-02-03",
    "impact_type": "struck_down_in_part", "explanation": "Part (b) no longer counts.",
    "court": "Supreme Court of the United States",
    "laws": [{"citation": "Test Code § 1", "words": "no person may burn a flag"}],
}


def _shown(db, text, times=1):
    node = make_code_node(db, make_jurisdiction(db))
    version = make_statute_version(db, node, raw_text=text)
    for _ in range(times):
        migration.publish(db.connection(), [RULING])
    db.expire_all()
    return [r["explanation"] for r in get_verified_judicial_treatment(db, [node.id], {version.id})[node.id]]


def test_a_law_with_the_words_the_court_ruled_on_gets_the_ruling(db_session):
    assert _shown(db_session, "(b) No.\nno person\n may burn a fl\xadag.") == ["Part (b) no longer counts."]


def test_a_law_that_was_rewritten_gets_none(db_session):
    assert _shown(db_session, "(b) Repealed.") == []


def test_a_ruling_is_not_added_twice(db_session):
    assert len(_shown(db_session, "no person may burn a flag", times=2)) == 1


def test_every_ruling_is_complete():
    rulings = json.loads(migration.RULINGS.read_text("utf-8"))
    pairs = [(law["citation"], r["case_citation"]) for r in rulings for law in r["laws"]]
    assert len(pairs) == len(set(pairs)) == 67
    for r in rulings:
        assert r["impact_type"] in {"struck_down_whole", "struck_down_in_part", "narrowed"}
        assert r["explanation"].endswith((".", ")."))
        assert all(law["words"] is None or law["words"].strip() for law in r["laws"])
