"""law-engine: fetch, load, verify and measure US primary law.

  law-engine load CODES...          load states (code and constitution), US (Constitution,
                                    U.S. Code and CFR) or 'all', fetching whatever is not
                                    in --data yet; or one part: US-constitution,
                                    US-statutes, US-regulations, CA-constitution,
                                    CA-statutes, IA-regulations; or 'constitutions' or
                                    'regulations' for every state's
  law-engine download [CODES...]    only fetch the state codes, checksum-verified
  law-engine collect JOB            only fetch one body of law that is read page by page,
                                    such as IL-regulations; a repeat goes on where it stopped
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
from law_engine.sources.state_constitutions import SITES, StateConstitution
from law_engine.sources.state_regulations import BOOKS, StateRegulations
from law_engine.sources.us_constitution import USConstitution
from law_engine.sources.uscode import USCode


def dsn() -> str:
    raw = os.environ.get("API_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not raw:
        sys.exit("Set API_DATABASE_URL to the target database.")
    return raw.replace("postgresql+psycopg://", "postgresql://")


FEDERAL = {"US-constitution": USConstitution, "US-statutes": USCode, "US-regulations": ECFR}


def source(root: Path, job: str):
    if job in FEDERAL:
        return FEDERAL[job](root / job)
    code, _, body = job.partition("-")
    if body == "constitution":
        return StateConstitution(root / job, code)
    return StateRegulations(root / job, code) if body == "regulations" else OpenStateCodes(root, code)


def jobs_for(codes: list[str]) -> tuple[list[str], list[str]]:
    """The jobs that a list of codes asks for, and the codes that name none."""
    everything = [*FEDERAL, *(f"{c}-statutes" for c in coverage.state_codes()), *(f"{c}-constitution" for c in SITES),
                  *(f"{c}-regulations" for c in BOOKS)]
    named = {j.upper(): [j] for j in everything}
    for j in everything:
        named.setdefault(j.partition("-")[0], []).append(j)
    named["ALL"] = everything
    for group, body in (("CONSTITUTIONS", "-constitution"), ("REGULATIONS", "-regulations")):
        named[group] = [j for j in everything if j.endswith(body) and j not in FEDERAL]
    wanted = {j for c in codes for j in named.get(c.upper(), [])}
    return [j for j in everything if j in wanted], [c for c in codes if c.upper() not in named]


def load_one(root: Path, job: str, max_shrink: float) -> str:
    try:
        return _load_one(root, job, max_shrink)
    except httpx.HTTPStatusError as exc:
        # This error can't be sent between processes: it would stop every other load too.
        raise OSError(str(exc)) from None


def _load_one(root: Path, job: str, max_shrink: float) -> str:
    start = time.monotonic()
    src = source(root, job)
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
    c = sub.add_parser("collect")
    c.add_argument("job", choices=[*(f"{x}-constitution" for x in SITES), *(f"{x}-regulations" for x in BOOKS)], metavar="JOB")
    c.add_argument("--data", type=Path, default=Path("data"))
    sub.add_parser("coverage")
    a = p.parse_args(argv)

    if a.command == "coverage":
        with psycopg.connect(dsn()) as conn:
            coverage.sync_catalog(conn)
            print(coverage.report(conn))
        return 0

    if a.command == "collect":
        src = source(a.data, a.job)
        print(f"{a.job}: {len(src.found)} sections read, {len(getattr(src, 'missing', []))} listed but not read")
        return 0

    jobs_wanted, unknown = jobs_for(a.codes or ["all"])
    if unknown:
        p.error(f"no source for: {', '.join(unknown)}")
    states = [j.removesuffix("-statutes") for j in jobs_wanted if j.endswith("-statutes") and j not in FEDERAL]
    open_state_codes.download(a.data, states)
    if a.command == "download":
        return 0

    # Largest first keeps the workers evenly busy.
    size = {f"{c}-statutes": (a.data / c / "data.jsonl.gz").stat().st_size for c in states}
    jobs_wanted.sort(key=lambda j: (j not in FEDERAL, -size.get(j, 0)))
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
