"""Loads against a migrated Postgres (API_DATABASE_URL); every test rolls back."""

import gzip
import json
from dataclasses import replace
from datetime import date

import psycopg
import pytest

from law_engine import coverage
from law_engine.cli import dsn
from law_engine.loader import ShrinkError, load
from law_engine.model import Jurisdiction, LawRecord, Level, Release, Source
from law_engine.sources.open_state_codes import OpenStateCodes, _copied_on, _normalise, _path, canonical_hash
from law_engine.sources.state_supplements import SITES

SOURCE = Source("t-1", "Test edition", "P", False, "https://x.test", "PD", "Credit P", date(2026, 1, 1), None)
PLACE = Jurisdiction("WY", "Testland", "state")
TITLE = Level("title", "1", "Courts")


def release(day=date(2026, 1, 1), expected=None):
    return Release(replace(SOURCE, retrieved_on=day), PLACE, "statutes", "T:", expected)


def law(n, text="Text.", **kw):
    return LawRecord(f"T:{n}", f"Test. Stat. § {n}", str(n), f"Heading {n}", text, (TITLE,), "https://x.test", "test", **kw)


@pytest.fixture()
def conn():
    with psycopg.connect(dsn()) as c:
        yield c
        c.rollback()


def versions(conn, n):
    return conn.execute(
        """SELECT v.raw_text, v.status, v.end_date, v.end_reason, v.effective_date_basis FROM statute_version v
           JOIN code_node c ON c.id = v.code_node_id WHERE c.source_identifier = %s
           ORDER BY v.end_date NULLS LAST""", (f"T:{n}",)).fetchall()


def test_first_load_builds_the_tree_and_search(conn):
    result = load(conn, release(), [law(1), law(2, effective_date=date(2020, 5, 5))])
    assert (result.sections, result.counts["nodes_new"], result.counts["versions_new"]) == (2, 3, 2)
    parent, crumb = conn.execute(
        """SELECT p.heading, c.breadcrumb FROM code_node c JOIN code_node p ON p.id = c.parent_id
           WHERE c.source_identifier = 'T:1'""").fetchone()
    assert (parent, crumb) == ("Courts", "Title 1: Courts")
    assert versions(conn, 1)[0][4] == "as_of_copy" and versions(conn, 2)[0][4] == "source"


def test_a_federal_title_is_named_for_its_own_code(conn):
    load(conn, replace(release(), title_form="{} U.S.C."), [law(1)])
    assert conn.execute(
        """SELECT p.citation, c.breadcrumb FROM code_node c JOIN code_node p ON p.id = c.parent_id
           WHERE c.source_identifier = 'T:1'""").fetchone() == ("Testland › 1 U.S.C.", "Title 1: Courts")


def test_loading_the_same_release_twice_changes_nothing(conn):
    load(conn, release(), [law(1), law(2)])
    again = load(conn, release(), [law(1), law(2)])
    assert not +again.counts


def test_long_dashes_in_citations_become_the_hyphen_people_type(conn):
    load(conn, release(), [replace(law(1), citation="Test. Stat. § 2000e–2", section_number="2000e–2")])
    assert conn.execute("SELECT citation, section_number FROM code_node WHERE source_identifier = 'T:1'").fetchone() == (
        "Test. Stat. § 2000e-2", "2000e-2")


def test_changed_text_keeps_the_old_version(conn):
    load(conn, release(), [law(1, "Old."), law(2)])
    load(conn, release(date(2026, 2, 1)), [law(1, "New."), law(2)])
    old, new = versions(conn, 1)
    assert old == ("Old.", "amended", date(2026, 2, 1), "text_changed", "as_of_copy")
    assert new[0] == "New." and new[2] is None
    assert len(versions(conn, 2)) == 1


def test_a_dropped_section_is_closed_but_not_called_repealed(conn):
    load(conn, release(), [law(n) for n in range(40)])
    load(conn, release(date(2026, 2, 1)), [law(n) for n in range(39)])
    ((_, status, ended, reason, _),) = versions(conn, 39)
    assert (status, ended, reason) == ("superseded", date(2026, 2, 1), "absent_from_source")


def test_a_release_that_lost_many_sections_is_refused(conn):
    load(conn, release(), [law(n) for n in range(10)])
    with pytest.raises(ShrinkError):
        load(conn, release(date(2026, 2, 1)), [law(1)])


def test_bad_records_are_counted_not_loaded(conn):
    result = load(conn, release(expected=3), [law(1), law(1), law(2, "  ")])
    assert result.sections == 1
    assert dict(result.rejects) == {"duplicate_identifier": 1, "empty_text": 1}
    assert coverage.record(conn, release(expected=3), result, 0) == "partial"


def test_an_older_loaders_row_is_adopted_with_its_id(conn):
    jid = conn.execute("INSERT INTO jurisdiction (level, name) VALUES ('state', 'Testland') RETURNING id").fetchone()[0]
    old = conn.execute(
        "INSERT INTO code_node (jurisdiction_id, node_type, citation) VALUES (%s, 'section', 'TEST. STAT. § 1') RETURNING id",
        (jid,)).fetchone()[0]
    result = load(conn, release(), [law(1)])
    assert result.counts["adopted"] == 1
    assert conn.execute("SELECT id FROM code_node WHERE source_identifier = 'T:1'").fetchone()[0] == old


def test_catalog_lists_every_jurisdiction_once_per_body_of_law(conn):
    codes = [j["code"] for j in coverage.catalog()]
    assert len(codes) == len(set(codes)) == 57 and len(coverage.state_codes()) == 51
    coverage.sync_catalog(conn)
    assert conn.execute("SELECT count(*) FROM law_coverage").fetchone()[0] == 57 * 3


def _edition(root, rows):
    folder = root / "WY"
    folder.mkdir()
    with gzip.open(folder / "data.jsonl.gz", "wt", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    with gzip.open(folder / "sections.jsonl.gz", "wt", encoding="utf-8") as fh:
        fh.writelines(json.dumps({"public_id": r["public_id"], "sha256": canonical_hash(r)}) + "\n" for r in rows)
    (folder / "MANIFEST.json").write_text(json.dumps({
        "version": "2026-Q4", "title": "T", "publisher": "P", "compiler": "C", "version_doi": "d", "name": "Wyoming",
        "sources": ["https://x.test"], "source_retrieved_at": ["2026-12-11", "2026-12-10"],
        "source_currency": "", "section_count": len(rows)}))
    return folder


def _row(n, text="Texte légal."):
    return {"jurisdiction": "WY", "citation": f"Wyo. Stat. § {n}", "section_number": str(n), "public_id": f"WY:{n}",
            "hierarchy": [{"level": "title", "num": "1", "name": None}], "heading": "H", "text": text,
            "status": "active", "effective_date": None, "source_version_date": None, "source_url": None, "edition": {}}


def test_a_section_altered_after_publication_is_not_loaded(monkeypatch, tmp_path):
    monkeypatch.delitem(SITES, "WY")
    folder = _edition(tmp_path, [_row(1), _row(2)])
    with gzip.open(folder / "data.jsonl.gz", "wt", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in [_row(1), _row(2, "Tampered.")])
    source = OpenStateCodes(tmp_path, "WY")
    assert [r.identifier for r in source.records()] == ["WY:1"]
    assert (source.hash_verified, source.hash_failed) == (1, 1)
    assert source.release.source.retrieved_on == date(2026, 12, 10)


@pytest.mark.parametrize("level, expected", [
    (("title", "16", "TITLE 16 JUVENILE PROCEEDINGS"), Level("title", "16", "JUVENILE PROCEEDINGS")),
    (("article", "", "Article 4. - SENATORIAL DISTRICTS"), Level("article", "4", "SENATORIAL DISTRICTS")),
    (("article", "10-16", "ARTICLE 16. MILITARY CODE"), Level("article", "10-16", "MILITARY CODE")),
    (("source_parent", "", "TITLE 33"), Level("title", "33", "")),
    (("act", "Act 105 of 2015", "Wage Act"), Level("act", "105 of 2015", "Wage Act")),
    (("title", "2", "Title Insurance"), Level("title", "2", "Title Insurance")),
    (("section", "1", "x"), None),
])
def test_hierarchy_labels(level, expected):
    assert _normalise(*level) == expected


def test_named_codes_and_repeated_levels():
    ca = {"jurisdiction": "CA", "public_id": "CA:PEN:187", "hierarchy": [{"level": "part", "num": "1", "name": "CRIMES"}]}
    assert [lv.label for lv in _path(ca)] == ["Penal Code", "Part 1"]
    wy = {"jurisdiction": "WY", "public_id": "WY:1", "hierarchy": [
        {"level": "article", "num": "1", "name": None}, {"level": "source_heading", "num": "", "name": "ARTICLE 1 - PARTITION"}]}
    assert _path(wy) == (Level("article", "1", "PARTITION"),)


@pytest.mark.parametrize("note, day", [
    ("Official2026 CRS edition; copied2026-11-30, not a claim.", date(2026, 11, 30)),
    ("official PDFs copied November30–December1,2026; source", date(2026, 11, 30)),
])
def test_copy_date_from_the_note(note, day):
    assert _copied_on({"name": "X", "source_currency": note}) == day
