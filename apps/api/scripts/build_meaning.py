"""Fills `law_meaning`, which search by meaning reads, for every current
section that has no row yet, and removes rows for text that was replaced.

    API_DATABASE_URL=... python scripts/build_meaning.py

Run it after loading laws. It can be stopped and run again: it carries on from
where it was. All 2.1 million sections took 13 minutes on four processors."""

import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.services.meaning import TEXT_CHARS, embed, law_text, signs  # noqa: E402

BATCH = 5000


def build(connection: psycopg.Connection) -> tuple[int, int]:
    """(rows added, rows removed)."""
    removed = connection.execute(
        """DELETE FROM law_meaning m WHERE NOT EXISTS (
               SELECT 1 FROM law_search ls
               WHERE ls.statute_version_id = m.statute_version_id AND ls.jurisdiction_id = m.jurisdiction_id)"""
    ).rowcount
    missing = connection.execute(
        """SELECT ls.jurisdiction_id, ls.statute_version_id FROM law_search ls
           LEFT JOIN law_meaning m USING (jurisdiction_id, statute_version_id)
           WHERE m.signs IS NULL ORDER BY 1, 2"""
    ).fetchall()
    for start in range(0, len(missing), BATCH):
        laws = connection.execute(
            """SELECT ls.jurisdiction_id, ls.statute_version_id, cn.heading, cn.breadcrumb, left(sv.raw_text, %s)
               FROM law_search ls JOIN code_node cn ON cn.id = ls.code_node_id
               JOIN statute_version sv ON sv.id = ls.statute_version_id
               WHERE ls.statute_version_id = ANY(%s)""",
            (TEXT_CHARS, [version for _, version in missing[start : start + BATCH]]),
        ).fetchall()
        vectors = embed([law_text(heading, breadcrumb, body) for _, _, heading, breadcrumb, body in laws])
        with connection.transaction(), connection.cursor() as cursor, cursor.copy(
            "COPY law_meaning (jurisdiction_id, statute_version_id, signs) FROM STDIN"
        ) as copy:
            for law, vector in zip(laws, vectors):
                copy.write_row((law[0], law[1], signs(vector)))
        print(f"{min(start + BATCH, len(missing)):,} of {len(missing):,}", flush=True)
    return len(missing), removed


if __name__ == "__main__":
    with psycopg.connect(settings.database_url.replace("postgresql+psycopg://", "postgresql://"), autocommit=True) as db:
        added, dropped = build(db)
        db.execute("VACUUM ANALYZE law_meaning")
    print(f"{added:,} sections added, {dropped:,} removed.")
