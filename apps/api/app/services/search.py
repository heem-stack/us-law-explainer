"""Search over the current text of every section, built for ~2 million rows.

A query runs as steps from most to least certain, stopping once a page is
full: exact citation, section number, words in headings and chapter names,
reviewed summaries, words anywhere, then all-but-one word. Every step is an
index lookup on `law_search` or `code_node`; nothing scans a table.

No step uses embeddings. The previous version ranked by vectors made from a
SHA-256 of the query, which are noise: "zzzqqq" returned laws. The column is
kept for a real model; until one fills it, a search that matches nothing
returns nothing.

Enforcement per spec §8: any plain-language summary surfaced in a result must
be human_reviewed = true, or omitted.
"""

import uuid
from collections import Counter

from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Session

from app.models import CodeNode, Jurisdiction
from app.services.query import Group, Plan, compile_tsquery, parse
from app.services.statutes import get_reviewed_summaries_by_version_ids

MAX_RESULTS = 200
# A common word can match hundreds of thousands of sections. Ranking reads each
# match, so rank at most this many; the heading step runs first and has already
# found the sections that are *about* the words.
RANK_LIMIT = 4000
# Without a chosen jurisdiction, near-identical state laws would fill the page.
PER_JURISDICTION = 2


class _Search:
    def __init__(self, db: Session, wanted: int, jurisdiction_id: uuid.UUID | None) -> None:
        self.db = db
        self.wanted = wanted
        self.jurisdiction_id = jurisdiction_id
        self.found: dict[uuid.UUID, uuid.UUID] = {}  # version id -> jurisdiction id, best first

    @property
    def full(self) -> bool:
        return len(self.found) >= self.wanted

    def add(self, sql: str, **params) -> None:
        where = "AND ls.jurisdiction_id = :jid" if self.jurisdiction_id else ""
        if self.jurisdiction_id:
            params["jid"] = self.jurisdiction_id
        for version_id, jurisdiction_id in self.db.execute(text(sql.format(jurisdiction=where)), params):
            self.found.setdefault(version_id, jurisdiction_id)

    def citations(self, candidates: list[str]) -> None:
        self.add(
            """SELECT ls.statute_version_id, ls.jurisdiction_id
               FROM code_node cn JOIN law_search ls ON ls.code_node_id = cn.id
               WHERE lower(cn.citation) = ANY(:candidates) {jurisdiction}
               ORDER BY cn.sort_order LIMIT 20""",
            candidates=candidates,
        )

    def section_number(self, number: str, section_words: list[str]) -> None:
        # Every other word must fit the citation or chapter ("penal code"), so
        # the 18 in "can an 18 year old buy beer" is not read as a section.
        fits = " & ".join(f"'{w}':*B" for w in section_words if w.isalnum())
        self.add(
            """SELECT ls.statute_version_id, ls.jurisdiction_id
               FROM code_node cn JOIN law_search ls ON ls.code_node_id = cn.id
               WHERE lower(cn.section_number) = :number
                 AND (:fits = '' OR ls.tsv @@ to_tsquery('english', :fits)) {jurisdiction}
               ORDER BY length(cn.citation), cn.sort_order LIMIT 60""",
            number=number,
            fits=fits,
        )

    def words(self, match: str, rank: str) -> None:
        self.add(
            f"""SELECT id, jid FROM (
                  SELECT ls.statute_version_id AS id, ls.jurisdiction_id AS jid, ls.tsv
                  FROM law_search ls WHERE ls.tsv @@ to_tsquery('english', :match) {{jurisdiction}}
                  LIMIT {RANK_LIMIT}) m
                ORDER BY ts_rank('{{{{0.05,0.1,0.3,1.0}}}}', tsv, to_tsquery('english', :rank), 1) DESC, id
                LIMIT {MAX_RESULTS}""",
            match=match,
            rank=rank,
        )

    def reviewed_summaries(self, match: str) -> None:
        self.add(
            """SELECT ls.statute_version_id, ls.jurisdiction_id
               FROM plain_language_summary s JOIN law_search ls ON ls.statute_version_id = s.statute_version_id
               WHERE s.human_reviewed
                 AND to_tsvector('english', s.summary_text) @@ to_tsquery('english', :match) {jurisdiction}
               ORDER BY ts_rank(to_tsvector('english', s.summary_text), to_tsquery('english', :match)) DESC
               LIMIT 50""",
            match=match,
        )


def _either(alternatives: list[list[Group]], excluded: str, weights: str = "") -> str:
    query = " | ".join(f"({compile_tsquery(groups, weights)})" for groups in alternatives)
    return f"({query}){excluded}"


def _run(search: _Search, plan: Plan) -> None:
    search.citations(plan.citations)
    if not search.found and plan.section_number:
        search.section_number(plan.section_number, plan.section_words)
    if search.found or not plan.alternatives:
        return  # they asked for a specific section and we have it

    excluded = "".join(f" & !({compile_tsquery([Group([p])])})" for p in plan.excluded if p)
    everything = _either(plan.alternatives, excluded)
    # Two spellings of the same step: first the person's own words in the
    # heading, then the legal synonyms too.
    search.words(_either(plan.alternatives, excluded, "A"), everything)
    if not search.full:
        search.words(_either(plan.alternatives, excluded, "AB"), everything)
    search.reviewed_summaries(everything)
    if not search.full:
        search.words(everything, everything)
    if not search.full:
        looser = [
            groups[:i] + groups[i + 1 :]
            for groups in plan.alternatives if len(groups) >= 3
            for i in range(len(groups))
        ]
        if looser:
            search.words(_either(looser, excluded), everything)


def _spread(found: dict[uuid.UUID, uuid.UUID]) -> list[uuid.UUID]:
    """Best first, but at most PER_JURISDICTION from one place per round."""
    seen: Counter[uuid.UUID] = Counter()
    order = []
    for position, (version_id, jurisdiction_id) in enumerate(found.items()):
        order.append((seen[jurisdiction_id] // PER_JURISDICTION, position, version_id))
        seen[jurisdiction_id] += 1
    return [version_id for _, _, version_id in sorted(order)]


def hybrid_search(
    db: Session, query: str, limit: int = 20, jurisdiction_id: uuid.UUID | None = None, offset: int = 0
) -> list[dict]:
    """jurisdiction_id restricts every step inside SQL. Without one, a place
    the query itself names ("... in Texas") does the same job."""
    names = {name: jid for name, jid in db.query(Jurisdiction.name, Jurisdiction.id)}
    plan = parse(query, list(names))
    if jurisdiction_id is None and plan.jurisdiction:
        jurisdiction_id = names[plan.jurisdiction]
    search = _Search(db, min(offset + limit, MAX_RESULTS), jurisdiction_id)
    _run(search, plan)
    ordered = list(search.found) if jurisdiction_id else _spread(search.found)
    page = ordered[offset : offset + limit]
    if not page:
        return []

    everything = _either(plan.alternatives, "") if plan.alternatives else ""
    rows = db.execute(
        text(
            """SELECT sv.id, sv.code_node_id,
                      CASE WHEN :q <> '' AND numnode(to_tsquery('english', :q)) > 0
                           THEN ts_headline('english', left(sv.raw_text, 50000), to_tsquery('english', :q),
                                            'StartSel="", StopSel="", MaxWords=45, MinWords=25, MaxFragments=1')
                           ELSE left(sv.raw_text, 280) END,
                      length(sv.raw_text)
               FROM statute_version sv WHERE sv.id = ANY(:ids)"""
        ).bindparams(bindparam("ids", type_=ARRAY(UUID(as_uuid=True)))),
        {"q": everything, "ids": page},
    )
    versions = {row[0]: row for row in rows}
    nodes = {n.id: n for n in db.query(CodeNode).filter(CodeNode.id.in_([v[1] for v in versions.values()]))}
    # One place decides whether a summary is fit to show, batched for the page.
    summaries = get_reviewed_summaries_by_version_ids(db, page)

    results = []
    for position, version_id in enumerate(page, start=offset + 1):
        _, node_id, passage, length = versions[version_id]
        node = nodes[node_id]
        summary = summaries.get(version_id)
        passage = " ".join(passage.split())
        results.append(
            {
                "statute_version_id": version_id,
                "code_node": node,
                "citation": node.citation,
                "heading": node.heading,
                "snippet": passage + ("..." if length > len(passage) else ""),
                "plain_language_summary": summary.summary_text if summary else None,
                "score": 1.0 / position,
            }
        )
    return results
