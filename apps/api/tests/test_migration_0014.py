import importlib.util
import json
from pathlib import Path

import sqlalchemy as sa

from tests.factories import make_code_node, make_jurisdiction

PATH = Path(__file__).parents[1] / "alembic/versions/0014_publish_findings.py"
spec = importlib.util.spec_from_file_location("migration_0014", PATH)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)
FINDINGS = json.loads(migration.FINDINGS.read_text("utf-8"))


def test_a_finding_goes_on_its_own_law_once(db_session):
    node = make_code_node(db_session, make_jurisdiction(db_session))
    other = {**FINDINGS[0], "citation": "Not Held § 9"}
    for _ in range(2):
        migration.publish(db_session.connection(), [{**FINDINGS[0], "citation": node.citation}, other])
    rows = db_session.execute(sa.text("SELECT code_node_id FROM demographic_impact_annotation WHERE finding_text = :t"),
                              {"t": FINDINGS[0]["finding_text"]}).scalars().all()
    assert rows.count(node.id) == 1 and None not in rows


def test_every_finding_names_its_source_and_law():
    for finding in FINDINGS:
        assert all(str(value).strip() for value in finding.values())
        assert finding["source_url"].startswith("https://")
