"""Row-selection query: which statute_version rows need a plain-language
draft. Separated from batch.py so it can be unit-tested against a throwaway
sqlite database without touching the Claude API or the real Postgres
database (see tests/test_selection.py)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from drafting.models import CodeNode, PlainLanguageSummary, StatuteVersion


def sections_needing_drafting(db: Session) -> list[tuple[StatuteVersion, str]]:
    """Every *current* statute_version that has no plain_language_summary
    row at all yet -- not "no reviewed row", none whatsoever. A row that
    already has an unreviewed draft is already mid-pipeline (sitting in
    apps/review's queue) and must not be redrafted/duplicated here.

    "Current" mirrors the definition already used elsewhere in this
    monorepo for this exact column (apps/ingestion/state's load.py and
    apps/api's get_current_statute_version both treat end_date IS NULL as
    the live version for a code_node): a re-ingestion closes out the old
    row's end_date and inserts a new row with end_date NULL, so exactly one
    row per code_node should have end_date IS NULL at any time.

    Returns (statute_version, citation) pairs -- the citation comes along
    for free from the join and is only used for readable batch-script
    output; models.StatuteVersion deliberately has no code_node
    relationship() (see models.py's docstring on why FKs/relationships are
    omitted), so it can't be read off the object itself.
    """
    already_drafted = select(PlainLanguageSummary.statute_version_id)
    rows = db.execute(
        select(StatuteVersion, CodeNode.citation)
        .join(CodeNode, StatuteVersion.code_node_id == CodeNode.id)
        .where(StatuteVersion.end_date.is_(None))
        .where(StatuteVersion.id.not_in(already_drafted))
        .order_by(CodeNode.citation)
    ).all()
    return [(version, citation) for version, citation in rows]
