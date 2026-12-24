"""Hybrid search: tsvector keyword search + pgvector semantic search,
combined with Reciprocal Rank Fusion (RRF) at the API layer.

Per tech spec §5: this avoids standing up a separate search engine for MVP
scale. Enforcement per §8: any plain-language summary surfaced in a result
must be human_reviewed = true, or omitted.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import CodeNode, PlainLanguageSummary, StatuteVersion
from app.services.embeddings import embed_query

RRF_K = 60
CANDIDATE_LIMIT = 50


@dataclass
class RankedHit:
    statute_version_id: uuid.UUID
    rank: int  # 1-indexed


def _keyword_ranked(db: Session, query: str, limit: int) -> list[RankedHit]:
    # websearch_to_tsquery (not plainto_tsquery) because it never raises a
    # syntax error on malformed/Google-style user input (quotes, "-exclude",
    # OR) -- the right default for a user-facing search box.
    rows = db.execute(
        text(
            """
            SELECT id
            FROM statute_version
            WHERE search_tsv @@ websearch_to_tsquery('english', :q)
            ORDER BY ts_rank(search_tsv, websearch_to_tsquery('english', :q)) DESC
            LIMIT :limit
            """
        ),
        {"q": query, "limit": limit},
    ).fetchall()
    return [RankedHit(statute_version_id=row[0], rank=i + 1) for i, row in enumerate(rows)]


def _semantic_ranked(db: Session, query: str, limit: int) -> list[RankedHit]:
    vector_literal = "[" + ",".join(repr(float(v)) for v in embed_query(query)) + "]"
    rows = db.execute(
        text(
            """
            SELECT id
            FROM statute_version
            WHERE embedding IS NOT NULL
            ORDER BY embedding <=> (:qvec)::vector
            LIMIT :limit
            """
        ),
        {"qvec": vector_literal, "limit": limit},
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


def hybrid_search(db: Session, query: str, limit: int = 20) -> list[dict]:
    keyword_hits = _keyword_ranked(db, query, CANDIDATE_LIMIT)
    semantic_hits = _semantic_ranked(db, query, CANDIDATE_LIMIT)
    fused = reciprocal_rank_fusion(keyword_hits, semantic_hits)[:limit]

    results = []
    for statute_version_id, score in fused:
        sv = db.get(StatuteVersion, statute_version_id)
        if sv is None:
            continue
        code_node = db.get(CodeNode, sv.code_node_id)
        snippet = sv.raw_text[:280].rstrip() + ("..." if len(sv.raw_text) > 280 else "")

        reviewed_summary = (
            db.query(PlainLanguageSummary)
            .filter(
                PlainLanguageSummary.statute_version_id == sv.id,
                PlainLanguageSummary.human_reviewed.is_(True),
            )
            .order_by(PlainLanguageSummary.reviewed_at.desc().nullslast())
            .first()
        )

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
