"""Batch-drafts plain_language_summary rows for every current statute_version
that doesn't have one yet (drafting.selection.sections_needing_drafting),
via the real Claude API (drafting.llm_drafting), inserting one row per
section with human_reviewed=False for apps/review's existing queue
(apps/review/app/routers/plain_language.py) to pick up.

NEVER sets human_reviewed=True anywhere in this module -- that is the human
reviewer's action alone, via apps/review's "approve" button. reviewed_by and
reviewed_at are always left NULL here.
"""
import argparse
import sys
import time
from dataclasses import dataclass

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from drafting.db import make_engine, make_session_factory
from drafting.llm_drafting import DEFAULT_MODEL, DraftingError, draft_plain_language_summary
from drafting.models import PlainLanguageSummary
from drafting.selection import sections_needing_drafting

MAX_COMMIT_ATTEMPTS = 3


@dataclass
class BatchRowResult:
    statute_version_id: str
    citation: str | None = None
    reading_grade_level: float | None = None
    in_band: bool | None = None
    attempts: int | None = None
    summary_text: str | None = None
    error: str | None = None


def run_batch(
    db: Session,
    *,
    limit: int | None = None,
    model: str = DEFAULT_MODEL,
    dry_run: bool = False,
) -> list[BatchRowResult]:
    """Drafts and inserts rows for up to `limit` sections that need one.

    `limit` exists specifically for the pilot-batch cost/quality checkpoint
    the project brief requires before any full ~1,000-section run: pass a
    small number (5-10) and inspect the results before removing it.

    `dry_run=True` drafts and scores every row (so you see real output and
    real grades) but rolls back the transaction instead of committing --
    nothing lands in the database. Each row still commits individually when
    dry_run=False, so a failure partway through a large batch keeps whatever
    already succeeded rather than losing it.
    """
    sections = sections_needing_drafting(db)
    if limit is not None:
        sections = sections[:limit]
    # Read each section's id/raw_text/citation into plain values right here,
    # right after the query, instead of keeping the ORM objects around and
    # re-reading their attributes later in the loop. Session.commit() (used
    # per row below) expires every object the session has loaded by default,
    # so by the second iteration `version.raw_text` would otherwise trigger
    # a fresh SELECT to re-fetch it -- which hit the same dropped-pooled-
    # connection problem as the INSERT itself in the real full run, but
    # outside the INSERT's own retry handling below.
    plain_sections = [
        (version.id, version.raw_text, citation) for version, citation in sections
    ]

    results: list[BatchRowResult] = []
    for version_id, raw_text, citation in plain_sections:
        try:
            draft = draft_plain_language_summary(raw_text, model=model)
        except DraftingError as exc:
            results.append(BatchRowResult(statute_version_id=str(version_id), error=str(exc)))
            continue

        # Neon's pooled endpoint (.env's "-pooler" host) has closed the
        # connection out from under this commit twice in the real full run
        # ("SSL connection has been closed unexpectedly"), each time after it
        # sat idle during the preceding multi-minute LLM call -- even with
        # pool_pre_ping enabled on the engine (drafting.db.make_engine), so
        # that alone isn't sufficient. Retry the commit itself, disposing the
        # pool first so the retry gets a genuinely fresh connection rather
        # than risking the same dead one. The draft is already in hand, so a
        # retry here costs nothing beyond a fresh INSERT.
        for attempt in range(1, MAX_COMMIT_ATTEMPTS + 1):
            row = PlainLanguageSummary(
                statute_version_id=version_id,
                summary_text=draft.summary_text,
                reading_grade_level=draft.reading_grade_level,
                model_used=draft.model_used,
                human_reviewed=False,
                reviewed_by=None,
                reviewed_at=None,
            )
            try:
                db.add(row)
                db.flush()
                if not dry_run:
                    db.commit()
                break
            except OperationalError:
                db.rollback()
                db.bind.dispose()
                if attempt == MAX_COMMIT_ATTEMPTS:
                    raise
                time.sleep(2)

        results.append(
            BatchRowResult(
                statute_version_id=str(version_id),
                citation=citation,
                reading_grade_level=draft.reading_grade_level,
                in_band=draft.in_band,
                attempts=draft.attempts,
                summary_text=draft.summary_text,
            )
        )

    if dry_run:
        db.rollback()

    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Draft plain-language summaries for statute sections that have none yet."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Draft at most N sections. Use a small number (5-10) for the pilot batch; "
        "omit only after the pilot has been reviewed and approved for the full run.",
    )
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Draft and score every section but roll back instead of committing -- "
        "nothing is written to the database.",
    )
    args = parser.parse_args()

    engine = make_engine()
    session_factory = make_session_factory(engine)
    with session_factory() as db:
        results = run_batch(db, limit=args.limit, model=args.model, dry_run=args.dry_run)

    ok = sum(1 for r in results if r.error is None)
    failed = len(results) - ok
    for r in results:
        if r.error is not None:
            print(f"FAILED {r.statute_version_id}: {r.error}", file=sys.stderr)
        else:
            band_flag = "in band" if r.in_band else "OUT OF BAND"
            print(
                f"{r.citation or r.statute_version_id}: grade={r.reading_grade_level} "
                f"({band_flag}, {r.attempts} attempt(s))"
            )
    print(f"\n{ok} drafted, {failed} failed" + (" (dry run, nothing committed)" if args.dry_run else ""))


if __name__ == "__main__":
    main()
