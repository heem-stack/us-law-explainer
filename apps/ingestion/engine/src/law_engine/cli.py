"""law-engine: fetch, load, verify and measure US primary law.

  law-engine download [CODES...]    fetch the state-code edition, checksum-verified
  law-engine load CODES...          load state codes (or 'all')
  law-engine coverage               rebuild the coverage ledger and print it
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import psycopg

from law_engine import coverage
from law_engine.loader import ShrinkError, load
from law_engine.sources import open_state_codes
from law_engine.sources.open_state_codes import OpenStateCodes


def dsn() -> str:
    raw = os.environ.get("API_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not raw:
        sys.exit("Set API_DATABASE_URL to the target database.")
    return raw.replace("postgresql+psycopg://", "postgresql://")


def load_state(root: Path, code: str, max_shrink: float) -> str:
    start = time.monotonic()
    src = OpenStateCodes(root, code)
    with psycopg.connect(dsn()) as conn:
        result = load(conn, src.release, src.records(), max_shrink=max_shrink)
        coverage.record(conn, src.release, result, src.hash_verified)
    expected = src.release.expected_sections
    flag = "" if result.sections == expected and not src.hash_failed else "  <-- INCOMPLETE"
    return (f"{code}: {result.sections}/{expected} sections, {src.hash_verified} checksums ok, "
            f"{src.hash_failed} failed, rejects {dict(result.rejects)}, warnings {dict(result.warnings)}, "
            f"changes {({k: v for k, v in result.counts.items() if v})}, {time.monotonic() - start:.0f}s{flag}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="law-engine", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("download", "load"):
        c = sub.add_parser(name)
        c.add_argument("codes", nargs="*" if name == "download" else "+")
        c.add_argument("--data", type=Path, default=Path("data/state-codes"))
        if name == "load":
            c.add_argument("--jobs", type=int, default=4)
            c.add_argument("--max-shrink", type=float, default=0.05,
                           help="refuse a release missing more than this share of current sections")
    sub.add_parser("coverage")
    a = p.parse_args(argv)

    if a.command == "coverage":
        with psycopg.connect(dsn()) as conn:
            coverage.sync_catalog(conn)
            print(coverage.report(conn))
        return 0

    codes = [c.upper() for c in a.codes] or ["ALL"]
    if "ALL" in codes:
        codes = coverage.state_codes()
    if unknown := set(codes) - set(coverage.state_codes()):
        p.error(f"no state-code source for: {', '.join(sorted(unknown))}")
    if a.command == "download":
        open_state_codes.download(a.data, codes)
        return 0

    # Largest first keeps the workers evenly busy.
    codes.sort(key=lambda c: -(a.data / c / "data.jsonl.gz").stat().st_size)
    failed = 0
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        jobs = {pool.submit(load_state, a.data, c, a.max_shrink): c for c in codes}
        for job in as_completed(jobs):
            try:
                line = job.result()
                failed += "INCOMPLETE" in line
                print(line, flush=True)
            except (ShrinkError, psycopg.Error, OSError, ValueError) as exc:
                failed += 1
                print(f"{jobs[job]}: FAILED, nothing changed: {exc}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
