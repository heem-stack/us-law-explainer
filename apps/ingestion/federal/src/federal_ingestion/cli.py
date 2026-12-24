"""End-to-end demonstration entrypoint.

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

    python -m federal_ingestion.cli                 # offline, from fixtures
    python -m federal_ingestion.cli --live --db out.db
    python -m federal_ingestion.cli --live --fr-date 2026-01-02
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from federal_ingestion.common.schema_writer import connect, write_document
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


def run(*, live: bool, db_path: str, fr_date: date = DEFAULT_FR_DATE) -> None:
    if live:
        uslm_xml = fetch_title_xml(1, DEFAULT_RELEASE_POINT)
        ecfr_xml = fetch_part_xml(1, "1", date.today().isoformat())
        ecfr_as_of = date.today()
        fr_xml = fetch_bulk_file(federal_register_day_url(fr_date.year, fr_date.month, fr_date.day))
        fr_issue_date = fr_date
    else:
        uslm_xml = (FIXTURES / "usc_title1_chapter1.xml").read_bytes()
        ecfr_xml = (FIXTURES / "ecfr_title1_part1.xml").read_bytes()
        ecfr_as_of = date(2026, 12, 22)
        fr_xml = (FIXTURES / "fr_rule_sample.xml").read_bytes()
        fr_issue_date = None  # the fixture's own <DATE> element is read instead

    uslm_doc = parse_uslm(uslm_xml)
    ecfr_doc = parse_ecfr_part(ecfr_xml, title_number=1, as_of=ecfr_as_of)
    fr_doc = parse_federal_register_day(fr_xml, issue_date=fr_issue_date)
    merged = normalize(uslm_doc, ecfr_doc, fr_doc)

    conn = connect(db_path)
    stats = write_document(conn, merged)
    conn.close()

    print(f"Wrote to {db_path}: {stats}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="fetch live data instead of using tests/fixtures")
    parser.add_argument("--db", default="federal.db", help="SQLite output path")
    parser.add_argument(
        "--fr-date",
        type=date.fromisoformat,
        default=DEFAULT_FR_DATE,
        help="Federal Register issue date to fetch in --live mode (YYYY-MM-DD)",
    )
    args = parser.parse_args()
    run(live=args.live, db_path=args.db, fr_date=args.fr_date)


if __name__ == "__main__":
    main()
