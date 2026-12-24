"""Tests the `cli.run()` entrypoint offline (against tests/fixtures/, no
network) end to end: fetch-or-load -> parse -> normalize -> write, across
all three wired sources (USLM, eCFR, GovInfo)."""

from federal_ingestion.cli import run
from federal_ingestion.common.schema_writer import connect


def test_offline_run_writes_all_three_sources(tmp_path):
    db_path = tmp_path / "federal.db"
    run(live=False, db_path=str(db_path))

    conn = connect(db_path)
    node_types = {row[0] for row in conn.execute("SELECT DISTINCT node_type FROM code_node")}
    # one node_type per source confirms USLM, eCFR, and GovInfo all made it
    # through normalize() and into the database, not just the first two.
    assert "section" in node_types  # USLM + eCFR both produce "section"
    assert "title" in node_types  # USLM only
    assert "part" in node_types  # eCFR only
    assert "final_rule" in node_types  # GovInfo only

    assert conn.execute("SELECT COUNT(*) FROM jurisdiction").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM statute_version").fetchone()[0] > 0


def test_offline_run_is_idempotent(tmp_path):
    db_path = tmp_path / "federal.db"
    run(live=False, db_path=str(db_path))
    run(live=False, db_path=str(db_path))  # second run against the same DB

    conn = connect(db_path)
    # every statute_version should still have exactly one *current* (end_date
    # IS NULL) row per code_node -- re-running offline twice must not double
    # up rows for unchanged text.
    current_counts = conn.execute(
        "SELECT code_node_id, COUNT(*) FROM statute_version WHERE end_date IS NULL GROUP BY code_node_id"
    ).fetchall()
    assert all(count == 1 for _, count in current_counts)
