import importlib.util
from pathlib import Path

import pytest

from app.models import CodeNode, DemographicImpactAnnotation, PlainLanguageSummary, StatuteVersion
from scripts.seed import refuse_shared_database
from tests.factories import make_code_node, make_impact, make_jurisdiction, make_statute_version, make_summary


MIGRATION = Path(__file__).parent.parent / "alembic/versions/0005_remove_seed_laws.py"


def remove_seed_data(db):
    """Runs the migration's own SQL inside the test's transaction."""
    spec = importlib.util.spec_from_file_location("remove_seed_laws", MIGRATION)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    db.flush()
    db.connection().exec_driver_sql(migration.UPGRADE)
    db.expire_all()


def test_seed_refuses_a_shared_database():
    refuse_shared_database("localhost")
    refuse_shared_database(None)
    with pytest.raises(SystemExit):
        refuse_shared_database("ep-something.neon.tech")


def _clear(db):
    """The test database may itself be seeded; start without seed rows. The
    fixture's outer transaction puts them back."""
    remove_seed_data(db)


def test_seed_removal_takes_seed_rows_and_keeps_real_ones(db_session):
    _clear(db_session)
    j = make_jurisdiction(db_session)
    title = make_code_node(db_session, j, node_type="title", citation="Seeded title")
    fake = make_code_node(db_session, j, citation="Seeded law", parent_id=title.id)
    fake_version = make_statute_version(db_session, fake, source_hash="fakehash-x")
    make_summary(db_session, fake_version, human_reviewed=True, reviewed_by="editor-jane-doe")
    make_impact(db_session, fake_version, reviewed_by="legal-editor-sam-lee")

    # A law that was seeded and later ingested for real.
    both = make_code_node(db_session, j, citation="Seeded then ingested")
    seeded = make_statute_version(db_session, both, source_hash="fakehash-y")
    real = make_statute_version(db_session, both, source_hash="realhash")
    make_summary(db_session, real, human_reviewed=True, reviewed_by="a real editor")
    db_session.add_all(
        DemographicImpactAnnotation(
            code_node_id=both.id, dimension="race", finding_text="f", source_name="s", source_url="https://e.org",
            source_year=2023, population_studied="p", added_by=added_by,
        )
        for added_by in ("editorial-staff-seed", "a real editor")
    )
    db_session.flush()
    gone = {fake.id, title.id}
    kept, real_id, seeded_id = both.id, real.id, seeded.id

    remove_seed_data(db_session)

    assert db_session.query(CodeNode).filter(CodeNode.id.in_(gone)).count() == 0
    assert db_session.query(CodeNode).filter_by(id=kept).count() == 1
    assert [v.id for v in db_session.query(StatuteVersion).filter_by(code_node_id=kept)] == [real_id]
    assert db_session.query(StatuteVersion).filter_by(id=seeded_id).count() == 0
    assert db_session.query(PlainLanguageSummary).filter_by(statute_version_id=real_id).count() == 1
    assert [a.added_by for a in db_session.query(DemographicImpactAnnotation).filter_by(code_node_id=kept)] == [
        "a real editor"
    ]


def test_seed_removal_leaves_a_seeded_version_with_real_review_work(db_session):
    _clear(db_session)
    node = make_code_node(db_session, make_jurisdiction(db_session), citation="Reviewed on top of seed text")
    version = make_statute_version(db_session, node, source_hash="fakehash-z")
    make_summary(db_session, version, human_reviewed=True, reviewed_by="a real editor")

    remove_seed_data(db_session)

    assert db_session.query(StatuteVersion).filter_by(id=version.id).count() == 1
    assert db_session.query(PlainLanguageSummary).filter_by(statute_version_id=version.id).count() == 1
