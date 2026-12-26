"""The coverage ledger: what law exists, what we hold, and what we lack.

The denominator is fixed: 57 jurisdictions (United States, 50 states, D.C.,
5 territories) times 3 bodies of law (constitution, statutes, regulations).
Every one of the 171 cells has a row, so a gap is a visible 'missing' row and
never an absence nobody notices.

A cell is 'complete' only when every section the source publishes was loaded,
nothing was rejected, and the source declares no gap of its own."""

from __future__ import annotations

import json
from functools import cache
from importlib.resources import files

import psycopg

from law_engine.model import Release

CORPORA = ("constitution", "statutes", "regulations")


@cache
def catalog() -> list[dict]:
    return json.loads(files("law_engine").joinpath("catalog.json").read_text("utf-8"))["jurisdictions"]


def state_codes() -> list[str]:
    return [j["code"] for j in catalog() if j["kind"] in ("state", "district")]


def sync_catalog(conn: psycopg.Connection) -> None:
    """Gives every cell a row, and every missing cell the catalog's reason for it."""
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO law_coverage (jurisdiction_code, jurisdiction_name, corpus, status, official_url, known_gaps)
               VALUES (%s,%s,%s,'missing',%s,%s) ON CONFLICT (jurisdiction_code, corpus) DO UPDATE SET
                   official_url = excluded.official_url, known_gaps = excluded.known_gaps
               WHERE law_coverage.status = 'missing'""",
            [(j["code"], j["name"], c, j.get(f"{c}_url"), j.get(f"{c}_gaps")) for j in catalog() for c in CORPORA],
        )


def record(conn: psycopg.Connection, release: Release, result, hash_verified: int) -> str:
    """Writes one cell from a finished load and returns its status."""
    entry = next(j for j in catalog() if j["code"] == release.jurisdiction.code)
    gaps = [entry[f"{release.corpus}_gaps"]] if entry.get(f"{release.corpus}_gaps") else []
    whole = entry.get(f"{release.corpus}_whole", not gaps)
    short = (release.expected_sections or result.sections) - result.sections
    if short > 0:
        whole = False
        gaps.append(f"{short:,} sections that the source lists had no text we could read, or failed our checks.")
    status = "complete" if whole and result.sections else "partial" if result.sections else "missing"
    conn.execute(
        """INSERT INTO law_coverage (jurisdiction_code, jurisdiction_name, corpus, status, source_id,
               expected_sections, loaded_sections, hash_verified, known_gaps, official_url, as_of, checked_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, now())
           ON CONFLICT (jurisdiction_code, corpus) DO UPDATE SET
               status = excluded.status, source_id = excluded.source_id,
               expected_sections = excluded.expected_sections, loaded_sections = excluded.loaded_sections,
               hash_verified = excluded.hash_verified, known_gaps = excluded.known_gaps,
               official_url = excluded.official_url, as_of = excluded.as_of, checked_at = now()""",
        (entry["code"], entry["name"], release.corpus, status, release.source.id, release.expected_sections,
         result.sections, hash_verified, " ".join(gaps) or None, entry.get(f"{release.corpus}_url"),
         release.source.retrieved_on),
    )
    return status


def report(conn: psycopg.Connection) -> str:
    rows = conn.execute(
        """SELECT corpus, count(*) FILTER (WHERE status = 'complete'), count(*) FILTER (WHERE status = 'partial'),
                  count(*) FILTER (WHERE status = 'missing'), sum(loaded_sections)
           FROM law_coverage GROUP BY corpus ORDER BY corpus""").fetchall()
    return "\n".join(f"{c}: {full} complete, {part} partial, {none} missing, {n:,} sections" for c, full, part, none, n in rows)
