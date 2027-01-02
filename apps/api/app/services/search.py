"""Search over the current text of every section, built for ~2 million rows.

A citation or section number is looked up exactly and answers alone. Anything
else runs several steps and merges their rankings: every word in the heading,
in the heading or chapter names, all but one in the heading with the rest in
the text, reviewed summaries, and words anywhere. The main laws on the topics a
question is about (`main_laws.py`) come first. Every step is an index lookup on `law_search`
or `code_node`; none scans a table. `scripts/check_search.py` measures it.

The sections closest in meaning (`meaning.py`) then get an equal vote, so laws
that say it in other words are found too. When no words match, meaning answers
alone only if the question has several real words: every text is close to
something, and "zzzqqq" must return nothing.

Enforcement per spec §8: any plain-language summary surfaced in a result must
be human_reviewed = true, or omitted.
"""

import re
import time
import uuid
from collections import Counter

import numpy as np
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload

from app.models import CodeNode, Jurisdiction, LawSource, StatuteVersion
from app.services import meaning
from app.services.in_force import TAIL, TOP, stated_dates
from app.services.query import Group, Plan, bare, compile_tsquery, in_law, landmarks, parse
from app.services.statutes import get_reviewed_summaries_by_version_ids

MAX_RESULTS = 200
# A common word can match hundreds of thousands of sections. Ranking reads each
# match from disk, so rank at most this many (3,000 found no more right laws).
RANK_LIMIT = 1000
# That reading is most of a search's work. The headings have by then found the
# sections that are *about* the words, so it only runs when they found fewer
# than this: no fewer right laws on the test questions, for half the reading.
ENOUGH = 20
# The places change only when laws are loaded.
PLACES_LAST = 600  # seconds
# Headings have their own small vector, cheap enough to rank them all.
HEAD_LIMIT = 50000
# How fast a step's vote fades with rank; small, so the first few count most.
RANK_CONSTANT = 10
# Words and meaning count equally: a law needs both to rank high, or to lead in one.
MEANING_WEIGHT = 1.0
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
        self.spare: dict[int, int] = {}  # step -> skip it when the ones before found this many
        self.params: dict = {}
        self.lead_steps: set[int] = set()
        self.near_step: int | None = None
        self.near: list[tuple[uuid.UUID, list[str | None]]] = []  # closest in meaning, with their words
        self.first: list[uuid.UUID] = []  # well-known laws for the idea, which lead whatever else is found

    def add(self, weight: float, sql: str, anywhere: bool = False, **params) -> None:
        """Plans a step. `run` sends it."""
        where = "AND ls.jurisdiction_id = :jid" if self.jurisdiction_id and not anywhere else ""
        step = len(self.steps)
        sql = re.sub(r"(?<!:):(?!jid\b)([a-z]+)", rf":\1_{step}", sql.format(jurisdiction=where))
        self.steps.append((weight, sql))
        self.params.update({f"{name}_{step}": value for name, value in params.items()})

    def run(self) -> None:
        """Reciprocal rank fusion: a law several steps rank well comes first,
        without comparing scores that mean different things."""
        if not self.steps:
            return
        parts = []
        for n, (_, sql) in enumerate(self.steps):
            about = "about" if n == self.near_step else "NULL::text[]"
            names = "vid, jid, about" if n == self.near_step else "vid, jid"
            unless = ""
            if n in self.spare:
                before = " UNION ".join(f"SELECT vid FROM s{i}" for i in range(n))
                unless = f"WHERE (SELECT count(*) FROM ({before}) found) < {self.spare[n]}"
            parts.append(
                f"s{n} AS MATERIALIZED (SELECT {n} AS step, row_number() OVER () AS place, vid, jid, {about} AS about"
                f" FROM ({sql}) s({names}) {unless})"
            )
        union = " UNION ALL ".join(f"SELECT * FROM s{n}" for n in range(len(parts)))
        sql = f"WITH {', '.join(parts)} {union} ORDER BY step, place"
        if self.jurisdiction_id:
            self.params["jid"] = self.jurisdiction_id
        for step, place, vid, jid, about in self.db.execute(text(sql), self.params).all():
            if step == self.near_step:
                self.near.append((vid, about))
                continue
            self.place[vid] = jid
            self.score[vid] += self.steps[step][0] / (RANK_CONSTANT + place - 1)
            if step in self.lead_steps:
                self.first.append(vid)
        self.steps, self.spare, self.params, self.lead_steps, self.near_step = [], {}, {}, set(), None

    def ordered(self) -> list[uuid.UUID]:
        best = sorted(self.score, key=lambda v: (-self.score[v], str(v)))
        if self.jurisdiction_id is None:
            best = _spread({v: self.place[v] for v in best})
        return best[:MAX_RESULTS]

    def lead_with(self, citations: list[str], anywhere: bool) -> None:
        self.lead_steps.add(len(self.steps))
        self.citations(citations, weight=100, anywhere=anywhere)

    def lead_with_section(self, number: str, code: list[str]) -> None:
        self.lead_steps.add(len(self.steps))
        self.section_number(number, code, weight=1000)

    def citations(self, candidates: list[str], weight: float = 1.0, anywhere: bool = False) -> None:
        self.add(
            weight,
            """SELECT ls.statute_version_id, ls.jurisdiction_id
               FROM code_node cn JOIN law_search ls ON ls.code_node_id = cn.id
               WHERE lower(cn.citation) COLLATE "C" = ANY(:candidates) {jurisdiction}
               ORDER BY array_position(:candidates, lower(cn.citation)), cn.sort_order LIMIT 20""",
            anywhere=anywhere,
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

    def section_number(self, number: str, section_words: list[str], weight: float = 1.0) -> None:
        # Every other word must fit the citation or chapter ("penal code"), so
        # the 18 in "can an 18 year old buy beer" is not read as a section.
        fits = " & ".join(f"'{w}':*B" for w in section_words if w.isalnum())
        self.add(
            weight,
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

    def closest(self, vector: np.ndarray) -> None:
        self.near_step = len(self.steps)
        # Without a jurisdiction, federal law: fifty states' versions of one
        # law would crowd everything else out.
        self.add(0, meaning.NEAREST_SQL, signs=meaning.signs(vector), place=self.jurisdiction_id)

    def words(self, weight: float, match: str, rank: str, unless_found: int) -> None:
        if unless_found:
            self.spare[len(self.steps)] = unless_found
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


def _run(search: _Search, plan: Plan, place: str | None, chosen: bool) -> list[uuid.UUID]:
    # Every section's citation has a number, a full stop or a § in it, so plain
    # words need no trip to look one up.
    if citations := [c for c in plan.citations if re.search(r"[\d.§]", c)]:
        search.citations(citations)
        search.run()
    if not search.score and plan.sure_citation:
        # "29 CFR 1910" is a part and "RCW 9A.32" a chapter: list its sections. A
        # citation can also end in a note: "39 C.F.R. § 956.2 (Rule 2)".
        # Anything else we do not hold, and a law that merely shares its
        # numbers would mislead.
        for weight, mark in ((100.0, " ("), (1.0, "."), (0.01, "-"), (0.0001, ":")):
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
    # Exact words, or -word, ask for every match.
    search.words(0.8, everything, everything, unless_found=ENOUGH if plan.question else 0)
    # Far weaker evidence, so it only ever fills in behind the rest. One word
    # out of two is a poor match, but better than an empty page.
    most = [groups for groups in looser if len(groups) >= 2]
    for some, unless_found in ((most, ENOUGH if plan.question else MAX_RESULTS), (looser if looser != most else [], 1)):
        if some:
            search.words(0.001, _either(some, excluded), everything, unless_found)
    if plan.named_section and place:
        search.lead_with_section(*plan.named_section)
    if not plan.excluded:
        if place is None:
            search.federal_headings(_either(plan.alternatives, ""))
        if known := landmarks(plan.said, place):
            # Federal law can be the answer to a question that names a state,
            # but not when the reader chose to see only that state.
            search.lead_with(known, anywhere=not chosen)
    vector = meaning.question_vector(plan.question, bare(plan.question), in_law(plan.question)) if plan.question else None
    if vector is not None and vector.any():
        search.closest(vector)
    search.run()
    by_words = search.ordered()
    if not plan.question:
        return by_words
    if not by_words:
        said = [word for group in plan.alternatives[0] for word in group.phrases[0]]
        if len(meaning.real_words(said)) < WORDS_FOR_MEANING_ALONE:
            return []
    merged = _with_meaning(by_words, meaning.closest_first(vector, search.near))
    return list(dict.fromkeys(search.first + merged))


def _with_meaning(by_words: list[uuid.UUID], by_meaning: list[uuid.UUID]) -> list[uuid.UUID]:
    score: Counter[uuid.UUID] = Counter()
    for weight, ranking in ((1.0, by_words), (MEANING_WEIGHT, by_meaning)):
        for rank, version_id in enumerate(ranking, start=1):
            score[version_id] += weight / (MEANING_RANK_CONSTANT + rank)
    return sorted(score, key=lambda v: (-score[v], str(v)))[:MAX_RESULTS]


_places: tuple[float, dict[str, uuid.UUID]] = (0.0, {})


def places_by_name(db: Session) -> dict[str, uuid.UUID]:
    global _places
    until, places = _places
    if not places or time.monotonic() > until:
        places = {name: jid for name, jid in db.query(Jurisdiction.name, Jurisdiction.id)}
        _places = (time.monotonic() + PLACES_LAST, places)
    return places


def _in_force_first(results: list[dict], in_force: list[bool]) -> list[dict]:
    """Where the page lists several laws with one number, the one that applies
    today takes the first of their places. Nothing else moves."""
    places: dict[tuple, list[int]] = {}
    for i, r in enumerate(results):
        places.setdefault((r["jurisdiction"].id, r["citation"].lower()), []).append(i)
    ordered = list(results)
    for group in places.values():
        for i, j in zip(group, sorted(group, key=lambda k: not in_force[k])):
            ordered[i] = {**results[j], "score": results[i]["score"]}
    return ordered


def hybrid_search(
    db: Session, query: str, limit: int = 20, jurisdiction_id: uuid.UUID | None = None, offset: int = 0,
) -> list[dict]:
    """jurisdiction_id restricts every step inside SQL. Without one, a place
    the query itself names ("... in Texas") does the same job."""
    names = places_by_name(db)
    chosen = jurisdiction_id is not None
    plan = parse(query, list(names))
    if jurisdiction_id is None and plan.jurisdiction:
        jurisdiction_id = names[plan.jurisdiction]
    place = next((name for name, jid in names.items() if jid == jurisdiction_id), None)
    # The whole ranking is made before the page is cut, so pages never overlap.
    page = _run(_Search(db, jurisdiction_id), plan, place, chosen)[offset : offset + limit]
    if not page:
        return []

    everything = _either(plan.alternatives, "") if plan.alternatives else ""
    rows = db.execute(
        select(
            StatuteVersion.id,
            CodeNode,
            text(
                """CASE WHEN :q <> '' AND numnode(to_tsquery('english', :q)) > 0
                        THEN ts_headline('english', left(statute_version.raw_text, 50000), to_tsquery('english', :q),
                                         'StartSel="", StopSel="", MaxWords=45, MinWords=25, MaxFragments=1')
                        ELSE left(statute_version.raw_text, 280) END"""
            ),
            func.length(StatuteVersion.raw_text),
            func.left(StatuteVersion.raw_text, 400),
            func.right(StatuteVersion.raw_text, TAIL),
            StatuteVersion.status,
            LawSource.attribution,
        )
        .join(CodeNode, CodeNode.id == StatuteVersion.code_node_id)
        .outerjoin(LawSource, LawSource.id == StatuteVersion.source_id)
        .where(StatuteVersion.id.in_(page))
        .options(joinedload(CodeNode.jurisdiction)),
        {"q": everything},
    )
    versions = {row[0]: row for row in rows}
    # One place decides whether a summary is fit to show, batched for the page.
    summaries = get_reviewed_summaries_by_version_ids(db, page)

    results: list[dict] = []
    in_force: list[bool] = []
    for position, version_id in enumerate(page, start=offset + 1):
        _, node, passage, length, begins, tail, status, attribution = versions[version_id]
        stated = stated_dates(node.heading, tail if length <= TAIL else f"{begins[:TOP]}\n{tail}")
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
                "stated_start": stated.starts,
                "stated_end": stated.ends,
                "attribution": attribution,
                "citation": node.citation,
                "heading": node.heading,
                "snippet": ("..." if starts_late else "") + passage + ("..." if length > len(passage) else ""),
                "plain_language_summary": summary.summary_text if summary else None,
                "score": 1.0 / position,
            }
        )
        in_force.append(stated.in_force)
    return _in_force_first(results, in_force)
