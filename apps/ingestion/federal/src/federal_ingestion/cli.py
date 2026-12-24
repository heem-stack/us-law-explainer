"""End-to-end demonstration / ingestion entrypoint.

Live mode (`--live`) fetches real data over the network (USLM Title 1,
eCFR Title 1 Part 1 as of today, and one Federal Register daily issue);
offline mode (default) parses the same real samples already captured under
`tests/fixtures/` during this workstream, so the whole pipeline —
fetch-or-load, parse, normalize, write — can be exercised without network
access. Congress.gov is not wired in here: it needs an API key this pass
didn't have (see `sources/congress/client.py`), and more fundamentally, it
produces `BillContext` records (legislative process data), not
code_node/statute_version rows — the documented schema (§4) has no table for
that yet, so there is nowhere for this entrypoint to write it. Its client
and parser are still exercised in the test suite against a mock fixture.

By default writes to a local SQLite file (`common/schema_writer.py`) --
pass `--postgres` to write to the real, live database instead
(`common/postgres_writer.py`, reads `POSTGRES_DATABASE_URL` from the
environment/`.env`). Use `--sources` to restrict which sources run in one
call, e.g. to scope a production write narrowly.

    python -m federal_ingestion.cli                              # offline, SQLite, from fixtures
    python -m federal_ingestion.cli --live --db out.db            # live, SQLite
    python -m federal_ingestion.cli --live --postgres --sources uslm,ecfr   # live, real database, USLM+eCFR only
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from federal_ingestion.common.ir import IRDocument
from federal_ingestion.normalize import normalize
from federal_ingestion.sources.ecfr.client import fetch_part_xml
from federal_ingestion.sources.ecfr.parser import parse_ecfr_part
from federal_ingestion.sources.govinfo.client import federal_register_day_url, fetch_bulk_file
from federal_ingestion.sources.govinfo.parser import parse_federal_register_day
from federal_ingestion.sources.uslm.client import ReleasePoint, fetch_title_xml
from federal_ingestion.sources.uslm.parser import parse_uslm

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"

# The release point this workstream's USLM sample was captured against (see
# the Downloads page at https://uscode.house.gov/download.html for the
# current one; it changes every time a new Public Law lands).
DEFAULT_RELEASE_POINT = ReleasePoint(congress=119, public_law_suffix="162not155")

# A known-good Federal Register issue date (Jan 2, 2026 was a Friday with a
# published issue; weekends/holidays have no issue, so --live's default
# can't simply be "today" without risking a 404 — pass --fr-date to pick a
# different one).
DEFAULT_FR_DATE = date(2026, 1, 2)

ALL_SOURCES = ("uslm", "ecfr", "govinfo")


def _collect_documents(*, live: bool, sources: tuple[str, ...], fr_date: date) -> list[IRDocument]:
    docs: list[IRDocument] = []

    if "uslm" in sources:
        uslm_xml = (
            fetch_title_xml(1, DEFAULT_RELEASE_POINT)
            if live
            else (FIXTURES / "usc_title1_chapter1.xml").read_bytes()
        )
        docs.append(parse_uslm(uslm_xml))

    if "ecfr" in sources:
        if live:
            # eCFR doesn't always have a snapshot for the literal current
            # date (confirmed: a live request for "today" 404ed when that
            # day's rendering wasn't published yet) -- ask the API what it
            # actually has instead of assuming "today" works.
            from federal_ingestion.sources.ecfr.client import fetch_titles

            title_info = next(t for t in fetch_titles() if t["number"] == 1)
            ecfr_as_of = date.fromisoformat(title_info["up_to_date_as_of"])
            ecfr_xml = fetch_part_xml(1, "1", ecfr_as_of.isoformat())
        else:
            ecfr_xml = (FIXTURES / "ecfr_title1_part1.xml").read_bytes()
            ecfr_as_of = date(2026, 12, 22)
        docs.append(parse_ecfr_part(ecfr_xml, title_number=1, as_of=ecfr_as_of))

    if "govinfo" in sources:
        if live:
            fr_xml = fetch_bulk_file(federal_register_day_url(fr_date.year, fr_date.month, fr_date.day))
            fr_issue_date = fr_date
        else:
            fr_xml = (FIXTURES / "fr_rule_sample.xml").read_bytes()
            fr_issue_date = None  # the fixture's own <DATE> element is read instead
        docs.append(parse_federal_register_day(fr_xml, issue_date=fr_issue_date))

    return docs


def run(
    *,
    live: bool,
    db_path: str,
    fr_date: date = DEFAULT_FR_DATE,
    postgres: bool = False,
    sources: tuple[str, ...] = ALL_SOURCES,
) -> None:
    merged = normalize(*_collect_documents(live=live, sources=sources, fr_date=fr_date))

    if postgres:
        from federal_ingestion.common import postgres_writer

        conn = postgres_writer.connect()
        try:
            stats = postgres_writer.write_document(conn, merged)
        finally:
            conn.close()
        print(f"Wrote to live Postgres: {stats}")
    else:
        from federal_ingestion.common.schema_writer import connect, write_document

        conn = connect(db_path)
        stats = write_document(conn, merged)
        conn.close()
        print(f"Wrote to {db_path}: {stats}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="fetch live data instead of using tests/fixtures")
    parser.add_argument("--db", default="federal.db", help="SQLite output path (ignored with --postgres)")
    parser.add_argument(
        "--postgres",
        action="store_true",
        help="write to the real Postgres database (POSTGRES_DATABASE_URL) instead of the SQLite mirror",
    )
    parser.add_argument(
        "--sources",
        default=",".join(ALL_SOURCES),
        help=f"comma-separated subset of {ALL_SOURCES} to run",
    )
    parser.add_argument(
        "--fr-date",
        type=date.fromisoformat,
        default=DEFAULT_FR_DATE,
        help="Federal Register issue date to fetch in --live mode (YYYY-MM-DD)",
    )
    args = parser.parse_args()
    sources = tuple(s.strip() for s in args.sources.split(",") if s.strip())
    run(live=args.live, db_path=args.db, fr_date=args.fr_date, postgres=args.postgres, sources=sources)


if __name__ == "__main__":
    main()
