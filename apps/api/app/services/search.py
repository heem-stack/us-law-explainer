"""Search over the current text of every section, built for ~2 million rows.

A citation or section number is looked up exactly and answers alone. Anything
else runs several steps and merges their rankings: every word in the heading,
in the heading or chapter names, all but one in the heading with the rest in
the text, reviewed summaries, and words anywhere. Well-known federal laws come
first when no state is chosen. Every step is an index lookup on `law_search`
or `code_node`; none scans a table. `scripts/check_search.py` measures it.

The sections closest in meaning (`meaning.py`) then get half a vote, so laws
that say it in other words are found too. When no words match, meaning answers
alone only if the question has several real words: every text is close to
something, and "zzzqqq" must return nothing.

Enforcement per spec §8: any plain-language summary surfaced in a result must
be human_reviewed = true, or omitted.
"""

import re
import uuid
from collections import Counter

from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Session, joinedload

from app.models import CodeNode, Jurisdiction
from app.services import meaning
from app.services.query import Group, Plan, compile_tsquery, landmarks, parse
from app.services.statutes import get_reviewed_summaries_by_version_ids

MAX_RESULTS = 200
# A common word can match hundreds of thousands of sections. Ranking reads each
# match from disk, so rank at most this many (3,000 found no more right laws); the heading step runs first and has already
# found the sections that are *about* the words.
RANK_LIMIT = 1000
# Headings have their own small vector, cheap enough to rank them all.
HEAD_LIMIT = 50000
# How fast a step's vote fades with rank; small, so the first few count most.
RANK_CONSTANT = 10
# Words against meaning: a law needs both to rank high, or to lead in one.
MEANING_WEIGHT = 0.5
MEANING_RANK_CONSTANT = 60
WORDS_FOR_MEANING_ALONE = 3
# Without a chosen jurisdiction, near-identical state laws would fill the page.
PER_JURISDICTION = 2


def _spread(found: dict[uuid.UUID, uuid.UUID]) -> list[uuid.UUID]:
    """Best first, but at most PER_JURISDICTION from one place per round."""
    seen: Counter[uuid.UUID] = Counter()
    order = []
    for position, (version_id, jurisdiction_id) in enumerate(found.items()):
        order.append((seen[jurisdiction_id] // PER_JURISDICTION, position, version_id))
        seen[jurisdiction_id] += 1
    return [version_id for _, _, version_id in sorted(order)]


class _Search:
    """Collects steps, runs them together, then merges their rankings.

    The database is a network trip away, and ten trips cost more than most of
    the steps themselves, so steps that don't depend on each other share one."""

    def __init__(self, db: Session, jurisdiction_id: uuid.UUID | None) -> None:
        self.db = db
        self.jurisdiction_id = jurisdiction_id
        self.place: dict[uuid.UUID, uuid.UUID] = {}  # version id -> jurisdiction id
        self.score: Counter[uuid.UUID] = Counter()
        self.steps: list[tuple[float, str]] = []
        self.params: dict = {}
        self.lead_step: int | None = None
        self.first: list[uuid.UUID] = []  # well-known laws for the idea, which lead whatever else is found

    def add(self, weight: float, sql: str, **params) -> None:
        """Plans a step. `run` sends it."""
        where = "AND ls.jurisdiction_id = :jid" if self.jurisdiction_id else ""
        step = len(self.steps)
        sql = re.sub(r"(?<!:):(?!jid\b)([a-z]+)", rf":\1_{step}", sql.format(jurisdiction=where))
        self.steps.append((weight, sql))
        self.params.update({f"{name}_{step}": value for name, value in params.items()})

    def run(self) -> None:
        """Reciprocal rank fusion: a law several steps rank well comes first,
        without comparing scores that mean different things."""
        if not self.steps:
            return
        union = " UNION ALL ".join(
            f"SELECT {n} AS step, row_number() OVER () AS place, s.* FROM ({sql}) s(vid, jid)"
            for n, (_, sql) in enumerate(self.steps)
        )
        if self.jurisdiction_id:
            self.params["jid"] = self.jurisdiction_id
        for step, place, vid, jid in self.db.execute(text(f"{union} ORDER BY step, place"), self.params).all():
            self.place[vid] = jid
            self.score[vid] += self.steps[step][0] / (RANK_CONSTANT + place - 1)
            if step == self.lead_step:
                self.first.append(vid)
        self.steps, self.params, self.lead_step = [], {}, None

    def ordered(self) -> list[uuid.UUID]:
        best = sorted(self.score, key=lambda v: (-self.score[v], str(v)))
        if self.jurisdiction_id is None:
            best = _spread({v: self.place[v] for v in best})
        return best[:MAX_RESULTS]

    def lead_with(self, citations: list[str]) -> None:
        self.lead_step = len(self.steps)
        self.citations(citations, weight=100)

    def citations(self, candidates: list[str], weight: float = 1.0) -> None:
        self.add(
            weight,
            """SELECT ls.statute_version_id, ls.jurisdiction_id
               FROM code_node cn JOIN law_search ls ON ls.code_node_id = cn.id
               WHERE lower(cn.citation) COLLATE "C" = ANY(:candidates) {jurisdiction}
               ORDER BY array_position(:candidates, lower(cn.citation)), cn.sort_order LIMIT 20""",
            candidates=candidates,
        )

    def citation_prefix(self, weight: float, prefix: str) -> None:
        self.add(
            weight,
            """SELECT ls.statute_version_id, ls.jurisdiction_id
               FROM code_node cn JOIN law_search ls ON ls.code_node_id = cn.id
               WHERE lower(cn.citation) COLLATE "C" >= :prefix AND lower(cn.citation) COLLATE "C" < :prefix || '~'
                 {jurisdiction}
               ORDER BY cn.sort_order LIMIT 200""",
            prefix=prefix,
        )

    def section_number(self, number: str, section_words: list[str]) -> None:
        # Every other word must fit the citation or chapter ("penal code"), so
        # the 18 in "can an 18 year old buy beer" is not read as a section.
        fits = " & ".join(f"'{w}':*B" for w in section_words if w.isalnum())
        self.add(
            1.0,
            """SELECT ls.statute_version_id, ls.jurisdiction_id
               FROM code_node cn JOIN law_search ls ON ls.code_node_id = cn.id
               WHERE lower(cn.section_number) = :number
                 AND (:fits = '' OR ls.tsv @@ to_tsquery('english', :fits)) {jurisdiction}
               ORDER BY length(cn.citation), cn.sort_order LIMIT 60""",
            number=number,
            fits=fits,
        )

    def headings(self, weight: float, head: str, rank: str, whole: str = "") -> None:
        """`head` must match the heading (or chapter names), `whole` the entire
        section. Dividing by heading length puts "Burglary" above
        "Possession of burglary tools by a contractor"."""
        also = "AND ls.tsv @@ to_tsquery('english', :whole)" if whole else ""
        self.add(
            weight,
            f"""SELECT id, jid FROM (
                  SELECT ls.statute_version_id AS id, ls.jurisdiction_id AS jid, ls.head
                  FROM law_search ls WHERE ls.head @@ to_tsquery('english', :head) {also} {{jurisdiction}}
                  LIMIT {HEAD_LIMIT}) m
                ORDER BY ts_rank('{{{{0,0,0.5,1.0}}}}', head, to_tsquery('english', :rank), 1) DESC, id
                LIMIT {MAX_RESULTS}""",
            head=head,
            rank=rank,
            **({"whole": whole} if whole else {}),
        )

    def federal_headings(self, head: str) -> None:
        """Federal law applies wherever the reader is, so with no state chosen
        a federal statute headed with their words goes ahead of any one state's."""
        self.add(
            50,
            """SELECT ls.statute_version_id, ls.jurisdiction_id
               FROM law_search ls JOIN code_node cn ON cn.id = ls.code_node_id
               WHERE ls.jurisdiction_id IN (SELECT id FROM jurisdiction WHERE level = 'federal')
                 AND ls.head @@ to_tsquery('english', :head) AND cn.source_identifier NOT LIKE 'cfr:%' {jurisdiction}
               ORDER BY ts_rank('{{0,0,0.5,1.0}}', ls.head, to_tsquery('english', :head), 1) DESC, cn.sort_order LIMIT 2""",
            head=head,
        )

    def words(self, weight: float, match: str, rank: str) -> None:
        self.add(
            weight,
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
            1.5,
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


def _run(search: _Search, plan: Plan, place: str | None) -> list[uuid.UUID]:
    if plan.citations:
        search.citations(plan.citations)
        search.run()
    if not search.score and plan.sure_citation:
        # "29 CFR 1910" is a part and "RCW 9A.32" a chapter: list its sections.
        # Anything else we do not hold, and a law that merely shares its
        # numbers would mislead.
        for weight, mark in ((1.0, "."), (0.01, "-"), (0.0001, ":")):
            search.citation_prefix(weight, plan.sure_citation + mark)
        search.run()
        return search.ordered()
    if not search.score and plan.section_number:
        search.section_number(plan.section_number, plan.section_words)
        search.run()
    if search.score or not plan.alternatives:
        return search.ordered()  # they asked for a specific section and we have it

    # -word applies to the whole section even when only headings are searched.
    barred = " & ".join(f"!({compile_tsquery([Group([p])])})" for p in plan.excluded if p)
    excluded = f" & {barred}" if barred else ""
    everything = _either(plan.alternatives, excluded)
    in_heading = _either(plan.alternatives, "", "A")
    search.headings(1.0, in_heading, in_heading, whole=barred)
    search.headings(0.5, _either(plan.alternatives, ""), everything, whole=barred)
    search.reviewed_summaries(everything)
    looser = [
        groups[:i] + groups[i + 1 :]
        for groups in plan.alternatives if len(groups) >= 2
        for i in range(len(groups))
    ]
    if looser:
        # "drunk driving penalties": the heading names the offence, the
        # penalties are in the text.
        search.headings(0.8, _either(looser, "", "A"), everything, whole=everything)
    search.words(0.8, everything, everything)
    if not plan.excluded:
        if place is None:
            search.federal_headings(_either(plan.alternatives, ""))
        if known := landmarks(plan.said, place):
            search.lead_with(known)
    search.run()
    if search.score:  # one word out of two is a poor match, but better than an empty page
        looser = [groups for groups in looser if len(groups) >= 2]
    if looser and len(search.score) < MAX_RESULTS:
        # Far weaker evidence, so it only ever fills in behind the rest.
        search.words(0.001, _either(looser, excluded), everything)
        search.run()
    by_words = search.ordered()
    if not plan.question:
        return by_words
    if not by_words:
        said = [word for group in plan.alternatives[0] for word in group.phrases[0]]
        if len(meaning.real_words(said)) < WORDS_FOR_MEANING_ALONE:
            return []
    merged = _with_meaning(search.db, plan.question, search.jurisdiction_id, by_words)
    return search.first + [version_id for version_id in merged if version_id not in search.first]


def _with_meaning(
    db: Session, question: str, jurisdiction_id: uuid.UUID | None, by_words: list[uuid.UUID]
) -> list[uuid.UUID]:
    score: Counter[uuid.UUID] = Counter()
    by_meaning = meaning.nearest(db, question, jurisdiction_id)
    for weight, ranking in ((1.0, by_words), (MEANING_WEIGHT, by_meaning)):
        for rank, version_id in enumerate(ranking, start=1):
            score[version_id] += weight / (MEANING_RANK_CONSTANT + rank)
    return sorted(score, key=lambda v: (-score[v], str(v)))[:MAX_RESULTS]


def places_by_name(db: Session) -> dict[str, uuid.UUID]:
    return {name: jid for name, jid in db.query(Jurisdiction.name, Jurisdiction.id)}


def hybrid_search(
    db: Session, query: str, limit: int = 20, jurisdiction_id: uuid.UUID | None = None, offset: int = 0,
    names: dict[str, uuid.UUID] | None = None,
) -> list[dict]:
    """jurisdiction_id restricts every step inside SQL. Without one, a place
    the query itself names ("... in Texas") does the same job.
    `names` saves reading the places again when the caller has them."""
    names = names or places_by_name(db)
    plan = parse(query, list(names))
    if jurisdiction_id is None and plan.jurisdiction:
        jurisdiction_id = names[plan.jurisdiction]
    place = next((name for name, jid in names.items() if jid == jurisdiction_id), None)
    # The whole ranking is made before the page is cut, so pages never overlap.
    page = _run(_Search(db, jurisdiction_id), plan, place)[offset : offset + limit]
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
                      length(sv.raw_text), left(sv.raw_text, 400), sv.status, src.attribution
               FROM statute_version sv LEFT JOIN law_source src ON src.id = sv.source_id WHERE sv.id = ANY(:ids)"""
        ).bindparams(bindparam("ids", type_=ARRAY(UUID(as_uuid=True)))),
        {"q": everything, "ids": page},
    )
    versions = {row[0]: row for row in rows}
    nodes = {
        n.id: n
        for n in db.query(CodeNode)
        .options(joinedload(CodeNode.jurisdiction))
        .filter(CodeNode.id.in_([v[1] for v in versions.values()]))
    }
    # One place decides whether a summary is fit to show, batched for the page.
    summaries = get_reviewed_summaries_by_version_ids(db, page)

    results = []
    for position, version_id in enumerate(page, start=offset + 1):
        _, node_id, passage, length, begins, status, attribution = versions[version_id]
        node = nodes[node_id]
        summary = summaries.get(version_id)
        passage = " ".join(passage.split())
        # A passage from the middle of a law must not read as its beginning.
        starts_late = not " ".join(begins.split()).startswith(passage[:40])
        results.append(
            {
                "statute_version_id": version_id,
                "code_node": node,
                "jurisdiction": node.jurisdiction,
                "status": status,
                "attribution": attribution,
                "citation": node.citation,
                "heading": node.heading,
                "snippet": ("..." if starts_late else "") + passage + ("..." if length > len(passage) else ""),
                "plain_language_summary": summary.summary_text if summary else None,
                "score": 1.0 / position,
            }
        )
    return results
