"""law-engine: fetch, load, verify and measure US primary law.

  law-engine load CODES...          load state codes, US (Constitution, U.S. Code and
                                    CFR, straight from the official sites) or 'all',
                                    fetching whatever is not in --data yet; or one part of
                                    US: US-constitution, US-statutes, US-regulations
  law-engine download [CODES...]    only fetch the state codes, checksum-verified
  law-engine coverage               rebuild the coverage ledger and print it
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import httpx
import psycopg

from law_engine import coverage
from law_engine.loader import ShrinkError, load
from law_engine.sources import open_state_codes
from law_engine.sources.ecfr import ECFR
from law_engine.sources.open_state_codes import OpenStateCodes
from law_engine.sources.us_constitution import USConstitution
from law_engine.sources.uscode import USCode


def dsn() -> str:
    raw = os.environ.get("API_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not raw:
        sys.exit("Set API_DATABASE_URL to the target database.")
    return raw.replace("postgresql+psycopg://", "postgresql://")


FEDERAL = {"US-constitution": USConstitution, "US-statutes": USCode, "US-regulations": ECFR}


def load_one(root: Path, job: str, max_shrink: float) -> str:
    start = time.monotonic()
    src = FEDERAL[job](root / job) if job in FEDERAL else OpenStateCodes(root, job)
    with psycopg.connect(dsn()) as conn:
        result = load(conn, src.release, src.records(), max_shrink=max_shrink)
        status = coverage.record(conn, src.release, result, getattr(src, "hash_verified", 0))
    expected = src.release.expected_sections
    facts = {
        "checksums ok": getattr(src, "hash_verified", 0), "checksums failed": getattr(src, "hash_failed", 0),
        "no law in them": dict(getattr(src, "skipped", {})), "listed but not read": getattr(src, "missing", [])[:10],
        "rejects": dict(result.rejects), "warnings": dict(result.warnings),
        "changes": {k: v for k, v in result.counts.items() if v},
    }
    detail = ", ".join(f"{k} {v}" for k, v in facts.items() if v)
    flag = "" if result.sections == expected else "  <-- INCOMPLETE"
    return f"{job}: {result.sections}/{expected} sections, {status}, {detail}, {time.monotonic() - start:.0f}s{flag}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="law-engine", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("download", "load"):
        c = sub.add_parser(name)
        c.add_argument("codes", nargs="*" if name == "download" else "+")
        c.add_argument("--data", type=Path, default=Path("data"))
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
        codes = ["US", *coverage.state_codes()]
    federal = [job for job in FEDERAL if "US" in codes or job.upper() in codes]
    if unknown := set(codes) - {"US", *map(str.upper, FEDERAL), *coverage.state_codes()}:
        p.error(f"no source for: {', '.join(sorted(unknown))}")
    states = [c for c in codes if not c.startswith("US")]
    open_state_codes.download(a.data, states)
    if a.command == "download":
        return 0

    # Largest first keeps the workers evenly busy.
    states.sort(key=lambda c: -(a.data / c / "data.jsonl.gz").stat().st_size)
    jobs_wanted = federal + states
    failed = 0
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        jobs = {pool.submit(load_one, a.data, c, a.max_shrink): c for c in jobs_wanted}
        for job in as_completed(jobs):
            try:
                line = job.result()
                failed += "INCOMPLETE" in line
                print(line, flush=True)
            except (ShrinkError, psycopg.Error, OSError, ValueError, httpx.HTTPError) as exc:
                failed += 1
                print(f"{jobs[job]}: FAILED, nothing changed: {exc}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
