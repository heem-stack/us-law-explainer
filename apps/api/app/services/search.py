"""Hybrid search: tsvector keyword search + pgvector semantic search,
combined with Reciprocal Rank Fusion (RRF) at the API layer.

Per tech spec §5: this avoids standing up a separate search engine for MVP
scale. Enforcement per §8: any plain-language summary surfaced in a result
must be human_reviewed = true, or omitted.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload

from app.models import StatuteVersion
from app.services.embeddings import embed_query
from app.services.statutes import get_reviewed_summaries_by_version_ids

RRF_K = 60
CANDIDATE_LIMIT = 50

# Restricts a `statute_version sv` query to only the current version per
# code_node -- same ordering as app/services/statutes.get_current_statute_
# version's `.order_by(end_date.is_(None).desc(), effective_date.desc())`
# (end_date IS NULL wins, i.e. still in force; otherwise most recently
# effective). Can't share the actual Python between the two: one is a
# single-code_node ORM lookup, this is a set-based filter applied across
# every candidate row in a search. If either ordering ever changes, change
# both -- found missing here when a code_node's superseded version (closed
# out via end_date, not deleted, by the versioning design) started showing
# up in search results alongside its replacement, both independently
# searchable and rankable, once a code_node first had more than one
# statute_version row in production.
_CURRENT_VERSION_JOIN = """
    JOIN (
        SELECT id, code_node_id,
               ROW_NUMBER() OVER (
                   PARTITION BY code_node_id
                   ORDER BY (end_date IS NULL) DESC, effective_date DESC
               ) AS rn
        FROM statute_version
    ) cv ON cv.id = sv.id AND cv.rn = 1
"""


@dataclass
class RankedHit:
    statute_version_id: uuid.UUID
    rank: int  # 1-indexed


def _keyword_ranked(
    db: Session, query: str, limit: int, jurisdiction_id: uuid.UUID | None
) -> list[RankedHit]:
    # websearch_to_tsquery (not plainto_tsquery) because it never raises a
    # syntax error on malformed/Google-style user input (quotes, "-exclude",
    # OR) -- the right default for a user-facing search box.
    rows = db.execute(
        text(
            f"""
            SELECT sv.id
            FROM statute_version sv
            {_CURRENT_VERSION_JOIN}
            JOIN code_node cn ON cn.id = sv.code_node_id
            WHERE sv.search_tsv @@ websearch_to_tsquery('english', :q)
              AND (CAST(:jurisdiction_id AS uuid) IS NULL OR cn.jurisdiction_id = CAST(:jurisdiction_id AS uuid))
            ORDER BY ts_rank(sv.search_tsv, websearch_to_tsquery('english', :q)) DESC
            LIMIT :limit
            """
        ),
        {"q": query, "limit": limit, "jurisdiction_id": jurisdiction_id},
    ).fetchall()
    return [RankedHit(statute_version_id=row[0], rank=i + 1) for i, row in enumerate(rows)]


def _citation_ranked(
    db: Session, query: str, limit: int, jurisdiction_id: uuid.UUID | None
) -> list[RankedHit]:
    """Exact/substring match against code_node.citation.

    Spec §5 requires keyword search to be 'tuned for exact citation lookup
    (e.g., "18 U.S.C. § 1001")'. statute_version.search_tsv only indexes
    raw_text (the statute's prose), which usually does not literally
    contain its own citation string -- so a citation-only query previously
    never matched via _keyword_ranked. This is a separate ranked list
    merged into the same RRF fusion, not a change to the generated
    search_tsv column (which can't reference code_node, a different
    table). Exact (case-insensitive) matches rank first, then substring
    matches ordered by citation length (closer to an exact match first).
    """
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = db.execute(
        text(
            f"""
            SELECT sv.id
            FROM statute_version sv
            {_CURRENT_VERSION_JOIN}
            JOIN code_node cn ON cn.id = sv.code_node_id
            WHERE cn.citation ILIKE :pattern ESCAPE '\\'
              AND (CAST(:jurisdiction_id AS uuid) IS NULL OR cn.jurisdiction_id = CAST(:jurisdiction_id AS uuid))
            ORDER BY (lower(cn.citation) = lower(:q)) DESC, length(cn.citation) ASC
            LIMIT :limit
            """
        ),
        {"q": query, "pattern": f"%{escaped}%", "limit": limit, "jurisdiction_id": jurisdiction_id},
    ).fetchall()
    return [RankedHit(statute_version_id=row[0], rank=i + 1) for i, row in enumerate(rows)]


def _semantic_ranked(
    db: Session, query: str, limit: int, jurisdiction_id: uuid.UUID | None
) -> list[RankedHit]:
    vector_literal = "[" + ",".join(repr(float(v)) for v in embed_query(query)) + "]"
    rows = db.execute(
        text(
            f"""
            SELECT sv.id
            FROM statute_version sv
            {_CURRENT_VERSION_JOIN}
            JOIN code_node cn ON cn.id = sv.code_node_id
            WHERE sv.embedding IS NOT NULL
              AND (CAST(:jurisdiction_id AS uuid) IS NULL OR cn.jurisdiction_id = CAST(:jurisdiction_id AS uuid))
            ORDER BY sv.embedding <=> (:qvec)::vector
            LIMIT :limit
            """
        ),
        {"qvec": vector_literal, "limit": limit, "jurisdiction_id": jurisdiction_id},
    ).fetchall()
    return [RankedHit(statute_version_id=row[0], rank=i + 1) for i, row in enumerate(rows)]


def reciprocal_rank_fusion(
    *ranked_lists: list[RankedHit], k: int = RRF_K
) -> list[tuple[uuid.UUID, float]]:
    scores: dict[uuid.UUID, float] = {}
    for ranked_list in ranked_lists:
        for hit in ranked_list:
            scores[hit.statute_version_id] = scores.get(hit.statute_version_id, 0.0) + 1.0 / (
                k + hit.rank
            )
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)


def hybrid_search(
    db: Session, query: str, limit: int = 20, jurisdiction_id: uuid.UUID | None = None
) -> list[dict]:
    """jurisdiction_id, when given, restricts every candidate list (keyword,
    citation, semantic) to statutes whose code_node belongs to that
    jurisdiction -- pushed down into each SQL query rather than filtered
    after RRF fusion, so the per-list LIMIT and ranking are computed over
    the correct candidate pool, not over all jurisdictions with results
    then discarded.

    Previously there was no way to pass a jurisdiction filter into search
    at all -- the route didn't accept the parameter, so FastAPI silently
    dropped it if a caller sent one, and "browse California, then search"
    returned results from every jurisdiction mixed together."""
    keyword_hits = _keyword_ranked(db, query, CANDIDATE_LIMIT, jurisdiction_id)
    citation_hits = _citation_ranked(db, query, CANDIDATE_LIMIT, jurisdiction_id)
    semantic_hits = _semantic_ranked(db, query, CANDIDATE_LIMIT, jurisdiction_id)
    fused = reciprocal_rank_fusion(keyword_hits, citation_hits, semantic_hits)[:limit]
    fused_ids = [statute_version_id for statute_version_id, _ in fused]

    # Batch-fetch everything needed for the final `limit` results in a
    # fixed small number of queries, instead of one-query-per-result (a
    # 20-result search previously issued ~60 extra round trips on top of
    # the 3 candidate-list queries -- found to be the dominant cost of a
    # /search request in a production latency investigation, far more
    # than the candidate queries themselves).
    statute_versions = (
        db.query(StatuteVersion)
        .options(joinedload(StatuteVersion.code_node))
        .filter(StatuteVersion.id.in_(fused_ids))
        .all()
        if fused_ids
        else []
    )
    versions_by_id = {sv.id: sv for sv in statute_versions}

    # Single enforcement-filtered batch query, reusing the same
    # human_reviewed predicate as app/services/statutes.get_reviewed_summary
    # -- still exactly one place deciding whether a summary is fit to show,
    # just batched rather than one query per result.
    reviewed_summaries_by_version = get_reviewed_summaries_by_version_ids(db, fused_ids)

    results = []
    for statute_version_id, score in fused:
        sv = versions_by_id.get(statute_version_id)
        if sv is None:
            continue
        code_node = sv.code_node
        snippet = sv.raw_text[:280].rstrip() + ("..." if len(sv.raw_text) > 280 else "")
        reviewed_summary = reviewed_summaries_by_version.get(sv.id)

        results.append(
            {
                "statute_version_id": sv.id,
                "code_node": code_node,
                "citation": code_node.citation if code_node else "",
                "heading": code_node.heading if code_node else None,
                "snippet": snippet,
                "plain_language_summary": reviewed_summary.summary_text if reviewed_summary else None,
                "score": score,
            }
        )
    return results
