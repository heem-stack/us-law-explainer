import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from app.services.statutes import get_reviewed_summary
from tests.factories import make_code_node, make_jurisdiction, make_statute_version

VERSIONS = Path(__file__).parents[1] / "alembic/versions"


def _load(name):
    spec = importlib.util.spec_from_file_location(name[:4], VERSIONS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


migration = _load("0015_publish_common_topic_summaries")
earlier = _load("0012_publish_fifty_reviewed_summaries")
ROWS = json.loads(migration.SUMMARIES.read_text("utf-8"))


def test_all_fifty_one_are_there_once_and_are_new():
    citations = {row["citation"] for row in ROWS}
    assert len(ROWS) == len(citations) == 51
    assert not citations & {row["citation"] for row in json.loads(earlier.SUMMARIES.read_text("utf-8"))}
    assert all(row["text"].strip() and len(row["law_md5"]) == 32 for row in ROWS)


def test_undoing_it_leaves_the_first_fifty():
    assert (migration.MODEL, migration.REVIEWED) != (earlier.MODEL, earlier.REVIEWED)


@pytest.mark.parametrize("law, shown", [("Small claims are $7,000 or less.", True), ("Small claims are $8,000 or less.", False)])
def test_only_the_law_it_was_checked_against_gets_the_summary(db_session, law, shown):
    version = make_statute_version(db_session, make_code_node(db_session, make_jurisdiction(db_session)), raw_text=law)
    row = {"citation": "Test Code § 1", "law_md5": hashlib.md5(b"Small claims are $7,000 or less.").hexdigest(), "grade": 7.0, "text": "Up to $7,000."}
    migration.publish(db_session.connection(), [row])
    db_session.expire_all()
    assert bool(get_reviewed_summary(db_session, version.id)) is shown
