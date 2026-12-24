"""Tests drafting.batch.run_batch end-to-end against a throwaway sqlite
database, with drafting.llm_drafting.draft_plain_language_summary
monkeypatched out -- never a real Ollama call or the live database."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from drafting import batch
from drafting.llm_drafting import DraftingError, DraftResult
from drafting.models import PlainLanguageSummary
from tests.conftest import make_code_node, make_statute_version


def _fake_draft(statute_text, *, model="llama3.1:8b", **kwargs):
    return DraftResult(
        summary_text=f"Plain version of: {statute_text}",
        reading_grade_level=5.0,
        model_used=model,
        in_band=True,
        attempts=1,
    )


def test_inserted_rows_are_never_human_reviewed(db, monkeypatch):
    monkeypatch.setattr(batch, "draft_plain_language_summary", _fake_draft)
    node = make_code_node(db)
    make_statute_version(db, node)

    results = batch.run_batch(db, limit=None, dry_run=False)

    assert len(results) == 1
    assert results[0].error is None
    rows = db.execute(select(PlainLanguageSummary)).scalars().all()
    assert len(rows) == 1
    assert rows[0].human_reviewed is False
    assert rows[0].reviewed_by is None
    assert rows[0].reviewed_at is None
    assert rows[0].model_used == "llama3.1:8b"
    assert rows[0].reading_grade_level == 5.0


def test_limit_caps_the_number_of_sections_drafted(db, monkeypatch):
    monkeypatch.setattr(batch, "draft_plain_language_summary", _fake_draft)
    for i in range(5):
        node = make_code_node(db, citation=f"{i} U.S.C. § {i}")
        make_statute_version(db, node, source_hash=f"hash{i}")

    results = batch.run_batch(db, limit=2, dry_run=False)

    assert len(results) == 2
    rows = db.execute(select(PlainLanguageSummary)).scalars().all()
    assert len(rows) == 2


def test_dry_run_drafts_and_scores_but_writes_nothing(db, monkeypatch):
    monkeypatch.setattr(batch, "draft_plain_language_summary", _fake_draft)
    node = make_code_node(db)
    make_statute_version(db, node)

    results = batch.run_batch(db, dry_run=True)

    assert len(results) == 1
    assert results[0].error is None
    assert results[0].reading_grade_level == 5.0
    rows = db.execute(select(PlainLanguageSummary)).scalars().all()
    assert rows == []


def test_drafting_error_on_one_section_does_not_abort_the_rest(db, monkeypatch):
    calls = {"n": 0}

    def flaky_draft(statute_text, *, model="llama3.1:8b", **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise DraftingError("simulated API failure")
        return _fake_draft(statute_text, model=model)

    monkeypatch.setattr(batch, "draft_plain_language_summary", flaky_draft)
    node_a = make_code_node(db, citation="1 U.S.C. § 1")
    make_statute_version(db, node_a, source_hash="a")
    node_b = make_code_node(db, citation="2 U.S.C. § 2")
    make_statute_version(db, node_b, source_hash="b")

    results = batch.run_batch(db, dry_run=False)

    assert len(results) == 2
    assert results[0].error == "simulated API failure"
    assert results[1].error is None
    rows = db.execute(select(PlainLanguageSummary)).scalars().all()
    assert len(rows) == 1


def test_no_sections_needing_drafting_returns_empty(db, monkeypatch):
    monkeypatch.setattr(batch, "draft_plain_language_summary", _fake_draft)
    results = batch.run_batch(db, dry_run=False)
    assert results == []


def test_only_queries_statute_version_once_even_with_commits_in_between(db, monkeypatch):
    """Regression test: the real full run crashed a third time with
    draft_plain_language_summary(version.raw_text, ...) itself raising
    OperationalError -- not the INSERT. Session.commit() (used per row)
    expires every loaded object by default, so touching a second section's
    .raw_text after the first section's commit silently re-queried the DB,
    outside the commit retry's try/except. run_batch must read each
    section's id/raw_text/citation into plain values up front, once, so it
    never needs the DB again for a section it already has in hand."""
    monkeypatch.setattr(batch, "draft_plain_language_summary", _fake_draft)
    node_a = make_code_node(db, citation="1 U.S.C. § 1")
    make_statute_version(db, node_a, source_hash="a")
    node_b = make_code_node(db, citation="2 U.S.C. § 2")
    make_statute_version(db, node_b, source_hash="b")
    db.commit()

    original_execute = db.execute
    select_count = {"statute_version": 0}

    def counting_execute(statement, *args, **kwargs):
        if "FROM statute_version" in str(statement):
            select_count["statute_version"] += 1
        return original_execute(statement, *args, **kwargs)

    monkeypatch.setattr(db, "execute", counting_execute)

    results = batch.run_batch(db, dry_run=False)

    assert len(results) == 2
    assert all(r.error is None for r in results)
    assert select_count["statute_version"] == 1


def test_retries_commit_once_on_dropped_connection_then_succeeds(db, monkeypatch):
    monkeypatch.setattr(batch, "draft_plain_language_summary", _fake_draft)
    monkeypatch.setattr(batch.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(db.bind, "dispose", lambda: None)
    node = make_code_node(db)
    make_statute_version(db, node)
    # Commit the fixture rows first: a dropped-connection retry rolls back
    # the failed insert's own transaction, which would otherwise also wipe
    # out these merely-flushed (not yet committed) setup rows -- unlike the
    # real batch, where sections_needing_drafting() always reads rows that
    # were already committed long before this run started.
    db.commit()

    original_flush = db.flush
    calls = {"n": 0}

    def flaky_flush():
        calls["n"] += 1
        if calls["n"] == 1:
            raise OperationalError("INSERT ...", {}, Exception("connection closed"))
        return original_flush()

    monkeypatch.setattr(db, "flush", flaky_flush)

    results = batch.run_batch(db, dry_run=False)

    assert len(results) == 1
    assert results[0].error is None
    assert calls["n"] == 2
    rows = db.execute(select(PlainLanguageSummary)).scalars().all()
    assert len(rows) == 1


def test_gives_up_after_max_commit_attempts(db, monkeypatch):
    monkeypatch.setattr(batch, "draft_plain_language_summary", _fake_draft)
    monkeypatch.setattr(batch.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(db.bind, "dispose", lambda: None)
    node = make_code_node(db)
    make_statute_version(db, node)
    db.commit()

    def always_fails():
        raise OperationalError("INSERT ...", {}, Exception("connection closed"))

    monkeypatch.setattr(db, "flush", always_fails)

    try:
        batch.run_batch(db, dry_run=False)
        assert False, "expected OperationalError to propagate after max attempts"
    except OperationalError:
        pass
