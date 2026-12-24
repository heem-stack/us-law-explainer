"""Tests the batch script's row-selection query against a throwaway sqlite
database (never live data) -- which sections need drafting."""
import uuid
from datetime import date

from drafting.models import PlainLanguageSummary
from drafting.selection import sections_needing_drafting
from tests.conftest import make_code_node, make_statute_version


def test_selects_current_version_with_no_summary_at_all(db):
    node = make_code_node(db, citation="1 U.S.C. § 1")
    version = make_statute_version(db, node)

    results = sections_needing_drafting(db)

    assert [v.id for v, _ in results] == [version.id]
    assert results[0][1] == "1 U.S.C. § 1"


def test_excludes_version_that_already_has_an_unreviewed_draft(db):
    node = make_code_node(db)
    version = make_statute_version(db, node)
    db.add(
        PlainLanguageSummary(
            id=uuid.uuid4(),
            statute_version_id=version.id,
            summary_text="An unreviewed draft already exists.",
            model_used="claude-sonnet-5-6",
            human_reviewed=False,
        )
    )
    db.flush()

    results = sections_needing_drafting(db)

    assert results == []


def test_excludes_version_that_already_has_a_reviewed_summary(db):
    node = make_code_node(db)
    version = make_statute_version(db, node)
    db.add(
        PlainLanguageSummary(
            id=uuid.uuid4(),
            statute_version_id=version.id,
            summary_text="A reviewed, published summary.",
            model_used="claude-sonnet-5-6",
            human_reviewed=True,
        )
    )
    db.flush()

    results = sections_needing_drafting(db)

    assert results == []


def test_excludes_non_current_version_even_without_a_summary(db):
    """A version with end_date set is superseded history, not the current
    text -- it should never be drafted even though it has no summary row."""
    node = make_code_node(db)
    make_statute_version(db, node, end_date=date(2021, 1, 1), source_hash="old")

    results = sections_needing_drafting(db)

    assert results == []


def test_includes_current_version_even_when_an_older_version_of_same_node_has_summary(db):
    node = make_code_node(db)
    old_version = make_statute_version(db, node, end_date=date(2021, 1, 1), source_hash="old")
    db.add(
        PlainLanguageSummary(
            id=uuid.uuid4(),
            statute_version_id=old_version.id,
            summary_text="Summary of the old, superseded text.",
            model_used="claude-sonnet-5-6",
            human_reviewed=True,
        )
    )
    current_version = make_statute_version(db, node, source_hash="new")
    db.flush()

    results = sections_needing_drafting(db)

    assert [v.id for v, _ in results] == [current_version.id]


def test_multiple_sections_ordered_by_citation(db):
    node_b = make_code_node(db, citation="2 U.S.C. § 2")
    version_b = make_statute_version(db, node_b, source_hash="b")
    node_a = make_code_node(db, citation="1 U.S.C. § 1")
    version_a = make_statute_version(db, node_a, source_hash="a")

    results = sections_needing_drafting(db)

    assert [v.id for v, _ in results] == [version_a.id, version_b.id]


def test_empty_database_returns_empty_list(db):
    assert sections_needing_drafting(db) == []
