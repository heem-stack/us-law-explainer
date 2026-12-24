"""End-to-end demonstration entrypoint.

Live mode (`--live`) fetches real data over the network (USLM Title 1 +
today's eCFR Title 1 Part 1); offline mode (default) parses the same real
samples already captured under `tests/fixtures/` during this workstream, so
the whole pipeline — fetch-or-load, parse, normalize, write — can be
exercised without network access. GovInfo and Congress.gov are not fetched
live here because the former's useful metadata search needs a key this pass
didn't have, and the latter needs one unconditionally (see
`sources/govinfo/client.py` and `sources/congress/client.py`); both are
still exercised in the test suite against real/mock fixtures.

    python -m federal_ingestion.cli                 # offline, from fixtures
    python -m federal_ingestion.cli --live --db out.db
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from federal_ingestion.common.schema_writer import connect, write_document
from federal_ingestion.normalize import normalize
from federal_ingestion.sources.ecfr.client import fetch_part_xml
from federal_ingestion.sources.ecfr.parser import parse_ecfr_part
from federal_ingestion.sources.uslm.client import ReleasePoint, fetch_title_xml
from federal_ingestion.sources.uslm.parser import parse_uslm

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"

# The release point this workstream's USLM sample was captured against (see
# the Downloads page at https://uscode.house.gov/download.html for the
# current one; it changes every time a new Public Law lands).
DEFAULT_RELEASE_POINT = ReleasePoint(congress=119, public_law_suffix="162not155")


def run(*, live: bool, db_path: str) -> None:
    if live:
        uslm_xml = fetch_title_xml(1, DEFAULT_RELEASE_POINT)
        ecfr_xml = fetch_part_xml(1, "1", date.today().isoformat())
        ecfr_as_of = date.today()
    else:
        uslm_xml = (FIXTURES / "usc_title1_chapter1.xml").read_bytes()
        ecfr_xml = (FIXTURES / "ecfr_title1_part1.xml").read_bytes()
        ecfr_as_of = date(2026, 12, 22)

    uslm_doc = parse_uslm(uslm_xml)
    ecfr_doc = parse_ecfr_part(ecfr_xml, title_number=1, as_of=ecfr_as_of)
    merged = normalize(uslm_doc, ecfr_doc)

    conn = connect(db_path)
    stats = write_document(conn, merged)
    conn.close()

    print(f"Wrote to {db_path}: {stats}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="fetch live data instead of using tests/fixtures")
    parser.add_argument("--db", default="federal.db", help="SQLite output path")
    args = parser.parse_args()
    run(live=args.live, db_path=args.db)


if __name__ == "__main__":
    main()
