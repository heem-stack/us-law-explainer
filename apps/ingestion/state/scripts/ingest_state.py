"""CLI entrypoint for running one state's adapter and loading the result
into the real Postgres database.

**Defaults to a dry run** -- fetches, writes within a transaction, prints
what *would* happen, then rolls back, leaving the live database completely
unchanged. Pass `--commit` to actually persist. This is deliberate given
`load.py`'s own transaction-discipline note: this script is where that
decision becomes a single, visible, explicit flag, not a silent default.

Usage:
    python scripts/ingest_state.py NY --law-id PEN --law-id EDN
    python scripts/ingest_state.py NY --law-id PEN --commit
"""

from __future__ import annotations

import argparse
import sys

from state_ingestion import load
from state_ingestion.registry import get_adapter_class


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state_abbr", help="Two-letter state abbreviation, e.g. NY")
    parser.add_argument(
        "--law-id",
        action="append",
        dest="law_ids",
        help="NY-specific: a law chapter id (e.g. PEN). Repeatable. Ignored for other states.",
    )
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Actually persist to the live database. Without this flag, the "
        "transaction is rolled back after printing what would have happened.",
    )
    args = parser.parse_args(argv)

    adapter_cls = get_adapter_class(args.state_abbr)
    if args.law_ids:
        adapter = adapter_cls(law_ids=args.law_ids)
    else:
        adapter = adapter_cls()

    print(f"Fetching {args.state_abbr} via {adapter_cls.__name__}...")
    document = adapter.fetch()
    print(
        f"Fetched {len(document.nodes)} code_node(s), "
        f"{len(document.statute_versions)} statute_version(s)."
    )

    conn = load.connect()
    try:
        result = load.write_document(conn, document)
        print("Load result:", result)
        if args.commit:
            conn.commit()
            print(">>> COMMITTED to the live database. <<<")
        else:
            conn.rollback()
            print(">>> DRY RUN: rolled back, live database unchanged. Pass --commit to persist. <<<")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
