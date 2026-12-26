"""Bulk, idempotent, set-based load of one release into Postgres.

COPY into temp tables, then a handful of set-based statements in ONE
transaction, so readers see the old release or the new one and never a mix.
Running the same release twice changes nothing.

What a new release can do to a section:
  new         -> node + version inserted
  same text   -> untouched
  new text    -> old version closed (end_reason text_changed), new one added
  gone        -> version closed as 'superseded' (end_reason absent_from_source).
                 We only know the source dropped it, so we do not say
                 'repealed'.
"""

from __future__ import annotations

import uuid
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

import psycopg

from law_engine.model import Jurisdiction, LawRecord, Release, Source, text_hash
from law_engine.screens import Screens

# Section ids are derived from the source's own stable key, so a rebuilt
# database keeps every URL and every annotation link.
_NAMESPACE = uuid.UUID("5b0f6f0e-3a57-5e0b-9d1f-1d6f7f1a7a10")


class ShrinkError(RuntimeError):
    """The new release is missing so many sections that the source is more
    likely broken than the law repealed."""


@dataclass
class LoadResult:
    sections: int = 0
    counts: Counter = field(default_factory=Counter)
    rejects: Counter = field(default_factory=Counter)
    warnings: Counter = field(default_factory=Counter)

# "42 U.S.C. § 2000e–2" is printed with a long dash that nobody types.
_DASHES = str.maketrans("‐‑‒–—−", "------")


def _heading(text: str | None) -> str | None:
    """Without the soft hyphens a printer left in ("em-ployer"): nobody sees
    them, and a search for the word misses it. One between spaces is a dash."""
    return text and text.replace(" \u00ad ", " - ").replace("\u00ad", "")


def node_uuid(jurisdiction: str, identifier: str) -> uuid.UUID:
    return uuid.uuid5(_NAMESPACE, f"{jurisdiction}|{identifier}")


def upsert_source(cur: psycopg.Cursor, s: Source) -> None:
    cur.execute(
        """INSERT INTO law_source (id, name, publisher, is_official, url, license, attribution,
                                   retrieved_on, currency_note)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
           ON CONFLICT (id) DO UPDATE SET name = excluded.name, publisher = excluded.publisher,
             is_official = excluded.is_official, url = excluded.url, license = excluded.license,
             attribution = excluded.attribution, retrieved_on = excluded.retrieved_on,
             currency_note = excluded.currency_note""",
        (s.id, s.name, s.publisher, s.is_official, s.url, s.license, s.attribution, s.retrieved_on, s.currency_note),
    )


def _jurisdiction_id(cur: psycopg.Cursor, j: Jurisdiction) -> uuid.UUID:
    # Held to the end of the transaction: two loads of one jurisdiction take
    # turns, while different jurisdictions run side by side.
    cur.execute("SELECT pg_advisory_xact_lock(hashtext('law_engine.' || %s))", (j.code,))
    cur.execute("SELECT id FROM jurisdiction WHERE level = %s AND name = %s", (j.level, j.name))
    if row := cur.fetchone():
        return row[0]
    cur.execute(
        "INSERT INTO jurisdiction (level, name, abbreviation) VALUES (%s,%s,%s) RETURNING id",
        (j.level, j.name, j.code),
    )
    return cur.fetchone()[0]


_STAGE = """
DROP TABLE IF EXISTS pg_temp.stage_node, pg_temp.stage_text;
CREATE TEMP TABLE stage_node (
    id uuid, identifier text, parent_identifier text, depth int, node_type text, citation text,
    section_number text, heading text, breadcrumb text, sort_order int, source_url text
) ON COMMIT DROP;
CREATE TEMP TABLE stage_text (
    identifier text, effective_date date, basis text, status text, raw_text text, raw_format text,
    source_hash text, source_id text
) ON COMMIT DROP;
"""


def _stage(cur: psycopg.Cursor, release: Release, records: Iterable[LawRecord], result: LoadResult) -> None:
    j = release.jurisdiction.code
    screens = Screens()
    containers: dict[str, tuple] = {}
    main = release.source.id
    copied = {source.id: source.retrieved_on for source in (release.source, *release.more_sources)}
    # Two COPY streams cannot share a connection, so text goes straight to the
    # server and the much smaller node rows wait in memory.
    sections: list[tuple] = []
    with cur.copy("COPY stage_text FROM STDIN") as copy:
        for n, r in enumerate(records):
            if not screens.accept(r):
                continue
            parent, trail = None, []
            for depth, level in enumerate(r.path):
                identifier = f"{parent or release.scope}/{level.key}"
                trail.append(level.label if level.label == level.name or not level.name else f"{level.label}: {level.name}")
                known = containers.get(identifier)
                names = [lv.label for lv in r.path[: depth + 1]]
                if depth == 0 and level.kind == "title" and level.num:
                    names = [release.title_form.format(level.num)]
                if known is None or (level.name and not known[7]):
                    containers[identifier] = (
                        node_uuid(j, identifier), identifier, parent, depth, level.kind,
                        f"{release.jurisdiction.name} › " + " › ".join(names),
                        None, _heading(level.name) or None, _heading(" › ".join(trail[:-1])) or None,
                        known[9] if known else len(containers), None,
                    )
                parent = identifier
            sections.append((
                node_uuid(j, r.identifier), r.identifier, parent, len(r.path), "section", r.citation.translate(_DASHES),
                r.section_number and r.section_number.translate(_DASHES), _heading(r.heading),
                _heading(" › ".join(trail)) or None, n, r.source_url,
            ))
            source_id = r.source_id or main
            copy.write_row((
                r.identifier, r.effective_date or copied[source_id], "source" if r.effective_date else "as_of_copy",
                r.status, r.text, r.raw_format, text_hash(r.text), source_id,
            ))
    with cur.copy("COPY stage_node FROM STDIN") as copy:
        for row in (*containers.values(), *sections):
            copy.write_row(row)
    result.sections = len(sections)
    result.rejects, result.warnings = screens.rejects, screens.warnings
    cur.execute("CREATE INDEX ON stage_node (identifier); CREATE INDEX ON stage_text (identifier)")
    cur.execute("ANALYZE stage_node; ANALYZE stage_text")


def load(
    conn: psycopg.Connection, release: Release, records: Iterable[LawRecord], *, max_shrink: float = 0.05
) -> LoadResult:
    """Loads one release. The caller commits or rolls back."""
    result = LoadResult()
    with conn.cursor() as cur:
        for source in (release.source, *release.more_sources):
            upsert_source(cur, source)
        jid = _jurisdiction_id(cur, release.jurisdiction)
        cur.execute(_STAGE)
        _stage(cur, release, records, result)
        params = {"j": jid, "scope": release.scope.replace("%", r"\%").replace("_", r"\_") + "%",
                  "as_of": release.source.retrieved_on}

        def run(name: str, sql: str) -> None:
            cur.execute(sql, params)
            if name:
                result.counts[name] += cur.rowcount

        # Reuse a row we already have: first by stable key, then by adopting a
        # section an older loader wrote (no key yet) when exactly one matches.
        # Adoption keeps the summaries and court rulings attached to it.
        run("", """UPDATE stage_node s SET id = n.id FROM code_node n
                   WHERE n.jurisdiction_id = %(j)s AND n.source_identifier = s.identifier""")
        run("adopted", """
            WITH old AS (
                SELECT lower(citation) c, (array_agg(id))[1] id FROM code_node
                WHERE jurisdiction_id = %(j)s AND source_identifier IS NULL AND node_type = 'section'
                GROUP BY 1 HAVING count(*) = 1),
            new AS (
                SELECT lower(citation) c, min(identifier) identifier FROM stage_node
                WHERE node_type = 'section' GROUP BY 1 HAVING count(*) = 1)
            UPDATE stage_node s SET id = old.id FROM old JOIN new USING (c)
            WHERE s.identifier = new.identifier
              AND NOT EXISTS (SELECT 1 FROM code_node n
                              WHERE n.jurisdiction_id = %(j)s AND n.source_identifier = s.identifier)""")
        # One statement: Postgres checks the parent foreign key at its end, so
        # children and parents can arrive together.
        run("nodes_new", """
            INSERT INTO code_node (id, jurisdiction_id, parent_id, node_type, citation, heading, sort_order,
                                   source_url, source_identifier, section_number, breadcrumb)
            SELECT s.id, %(j)s, p.id, s.node_type, s.citation, s.heading, s.sort_order, s.source_url,
                   s.identifier, s.section_number, s.breadcrumb
            FROM stage_node s LEFT JOIN stage_node p ON p.identifier = s.parent_identifier
            WHERE NOT EXISTS (SELECT 1 FROM code_node n WHERE n.id = s.id)""")
        run("nodes_updated", """
            UPDATE code_node n SET parent_id = p.id, node_type = s.node_type, citation = s.citation,
                heading = s.heading, sort_order = s.sort_order, source_url = s.source_url,
                source_identifier = s.identifier, section_number = s.section_number, breadcrumb = s.breadcrumb
            FROM stage_node s LEFT JOIN stage_node p ON p.identifier = s.parent_identifier
            WHERE n.id = s.id AND (n.parent_id, n.node_type, n.citation, n.heading, n.sort_order, n.source_url,
                                   n.source_identifier, n.section_number, n.breadcrumb)
                IS DISTINCT FROM (p.id, s.node_type, s.citation, s.heading, s.sort_order, s.source_url,
                                  s.identifier, s.section_number, s.breadcrumb)""")

        cur.execute(
            """SELECT count(*), count(*) FILTER (WHERE t.identifier IS NULL)
               FROM code_node n JOIN statute_version v ON v.code_node_id = n.id AND v.end_date IS NULL
               LEFT JOIN stage_text t ON t.identifier = n.source_identifier
               WHERE n.jurisdiction_id = %(j)s AND n.source_identifier LIKE %(scope)s""", params)
        current, gone = cur.fetchone()
        if current and gone / current > max_shrink:
            raise ShrinkError(
                f"{release.source.id}: {gone} of {current} current sections are absent from the new release "
                f"(limit {max_shrink:.0%}). Check the source, or raise --max-shrink if this is real."
            )
        run("versions_gone", """
            UPDATE statute_version v SET end_date = %(as_of)s, status = 'superseded',
                                         end_reason = 'absent_from_source'
            FROM code_node n WHERE v.code_node_id = n.id AND v.end_date IS NULL
              AND n.jurisdiction_id = %(j)s AND n.source_identifier LIKE %(scope)s
              AND NOT EXISTS (SELECT 1 FROM stage_text t WHERE t.identifier = n.source_identifier)""")
        run("versions_changed", """
            UPDATE statute_version v SET end_date = %(as_of)s,
                status = CASE WHEN v.source_hash = t.source_hash THEN v.status ELSE 'amended' END,
                end_reason = CASE WHEN v.source_hash = t.source_hash THEN 'status_changed' ELSE 'text_changed' END
            FROM stage_text t JOIN stage_node s USING (identifier)
            WHERE v.code_node_id = s.id AND v.end_date IS NULL
              AND (v.source_hash, v.status) IS DISTINCT FROM (t.source_hash, t.status)""")
        # A row an older loader wrote with the same text keeps its history and
        # gains the provenance it lacked.
        run("", """UPDATE statute_version v SET source_id = t.source_id
                   FROM stage_text t JOIN stage_node s USING (identifier)
                   WHERE v.code_node_id = s.id AND v.end_date IS NULL
                     AND v.source_id IS DISTINCT FROM t.source_id""")
        run("versions_new", """
            INSERT INTO statute_version (code_node_id, effective_date, effective_date_basis, status, raw_text,
                                         raw_format, source_hash, source_id)
            SELECT s.id, t.effective_date, t.basis, t.status, t.raw_text, t.raw_format, t.source_hash, t.source_id
            FROM stage_text t JOIN stage_node s USING (identifier)
            WHERE NOT EXISTS (SELECT 1 FROM statute_version v
                              WHERE v.code_node_id = s.id AND v.end_date IS NULL)""")
    return result
