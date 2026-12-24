"""Regression test for a Codex-cross-check finding: seed/seed_data.py
unconditionally deletes every jurisdiction/code_node/statute_version/
plain_language_summary/case_statute_impact row before reseeding, and nothing
stopped it from being run against a real (non-sqlite) DATABASE_URL, which
would destroy real data. It must refuse to run against anything but a local
sqlite file.
"""
import pytest

from seed.seed_data import RefusingToSeedNonSqliteDatabase, main


def test_seed_refuses_to_run_against_non_sqlite_database(monkeypatch):
    monkeypatch.setattr(
        "seed.seed_data.settings.database_url",
        "postgresql+psycopg2://user:pass@localhost:5432/real_production_db",
    )
    with pytest.raises(RefusingToSeedNonSqliteDatabase):
        main()
