"""Statute lookup, with the API-layer enforcement rule from tech spec §8:

    'The API layer -- not just the UI -- must filter on
    human_reviewed = true / verification_status = human_verified.
    Never trust the frontend alone to hide unreviewed content.'

Every read path in this module applies that filter before data leaves the
service layer, so no route can accidentally bypass it.
"""

import uuid
from datetime import date

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import (
    CaseStatuteImpact,
    CitationEdge,
    CodeNode,
    DemographicImpactAnnotation,
    PlainLanguageSummary,
    StatuteVersion,
)
from app.services.in_force import stated_dates
from app.services.references import mentioned


def get_current_statute_version(db: Session, code_node_id: uuid.UUID) -> StatuteVersion | None:
    """The version in force today. If none is, the one that ended last, and
    only then one that has not started: a new text can be loaded before the
    day it takes effect."""
    today = date.today()
    started = StatuteVersion.effective_date <= today
    not_ended = or_(StatuteVersion.end_date.is_(None), StatuteVersion.end_date > today)
    return (
        db.query(StatuteVersion)
        .filter(StatuteVersion.code_node_id == code_node_id)
        .order_by(started.desc(), not_ended.desc(), StatuteVersion.effective_date.desc())
        .first()
    )


def status_today(version: StatuteVersion) -> str:
    """The stored status says how a version ended, or will end. Until that day
    comes the law is still in force."""
    if version.end_date is not None and version.end_date > date.today():
        return "active"
    return version.status


def get_reviewed_summary(db: Session, statute_version_id: uuid.UUID) -> PlainLanguageSummary | None:
    """HARD RULE: only human_reviewed = true rows are ever returned."""
    return (
        db.query(PlainLanguageSummary)
        .filter(
            PlainLanguageSummary.statute_version_id == statute_version_id,
            PlainLanguageSummary.human_reviewed.is_(True),
        )
        .order_by(PlainLanguageSummary.reviewed_at.desc().nullslast())
        .first()
    )


def get_reviewed_summaries_by_version_ids(
    db: Session, statute_version_ids: list[uuid.UUID]
) -> dict[uuid.UUID, PlainLanguageSummary]:
    """Batched form of get_reviewed_summary for callers (search) that need
    the reviewed summary for many statute versions at once -- same HARD
    RULE (human_reviewed = true only), applied once in a single query
    instead of one query per statute version, to avoid an N+1 query
    pattern that measured as the dominant cost of a /search request (found
    during a production latency investigation: 63 queries for a 20-result
    search, ~3-4s even against a local, same-host database -- this
    multiplies badly once the database isn't co-located with the API)."""
    if not statute_version_ids:
        return {}
    rows = (
        db.query(PlainLanguageSummary)
        .filter(
            PlainLanguageSummary.statute_version_id.in_(statute_version_ids),
            PlainLanguageSummary.human_reviewed.is_(True),
        )
        .order_by(
            PlainLanguageSummary.statute_version_id,
            PlainLanguageSummary.reviewed_at.desc().nullslast(),
        )
        .all()
    )
    by_version: dict[uuid.UUID, PlainLanguageSummary] = {}
    for row in rows:
        # Rows arrive grouped by statute_version_id, newest reviewed_at
        # first within each group -- keep only the first (most recent) per
        # version, matching get_reviewed_summary's single-row behavior.
        by_version.setdefault(row.statute_version_id, row)
    return by_version


def get_verified_judicial_treatment(
    db: Session, code_node_ids: list[uuid.UUID], current_version_ids: set[uuid.UUID]
) -> dict[uuid.UUID, list[dict]]:
    """HARD RULE: only verification_status = 'human_verified' rows are ever
    returned -- this is what lets a statute be simultaneously 'on the books'
    (statute_version.status) and 'struck down by a court' (this table) without
    ever exposing an unverified AI candidate as if it were settled fact.

    Looks across every version of each law, not just the current one: any text
    change on re-ingestion opens a new statute_version row, and a verified
    strike-down on the previous row must not vanish and leave the law looking
    active. `applies_to_current_version` tells the reader which text it was
    about."""
    by_node: dict[uuid.UUID, list[dict]] = {node_id: [] for node_id in code_node_ids}
    if not code_node_ids:
        return by_node
    rows = (
        db.query(CaseStatuteImpact, StatuteVersion.code_node_id)
        .join(StatuteVersion, StatuteVersion.id == CaseStatuteImpact.statute_version_id)
        .filter(
            StatuteVersion.code_node_id.in_(code_node_ids),
            CaseStatuteImpact.verification_status == "human_verified",
        )
        .order_by(CaseStatuteImpact.decision_date.desc())
        .all()
    )
    for impact, node_id in rows:
        by_node[node_id].append(
            {
                "id": impact.id,
                "case_name": impact.case_name,
                "case_citation": impact.case_citation,
                "court": impact.court,
                "decision_date": impact.decision_date,
                "impact_type": impact.impact_type,
                "explanation": impact.explanation,
                "courtlistener_id": impact.courtlistener_id,
                "reviewed_at": impact.reviewed_at,
                "applies_to_current_version": impact.statute_version_id in current_version_ids,
            }
        )
    return by_node


def get_demographic_annotations(db: Session, code_node_id: uuid.UUID) -> list[DemographicImpactAnnotation]:
    # Curated by editorial staff (not AI-generated) in MVP per §6.3; the
    # NOT NULL constraints on source_name/source_url/source_year/
    # population_studied enforce "required at write time" at the DB level,
    # so no additional filter is needed here -- there is no "unreviewed"
    # state for this table in MVP.
    return (
        db.query(DemographicImpactAnnotation)
        .filter(DemographicImpactAnnotation.code_node_id == code_node_id)
        .order_by(DemographicImpactAnnotation.created_at.desc())
        .all()
    )


def get_version_history(db: Session, code_node_id: uuid.UUID) -> list[StatuteVersion]:
    return (
        db.query(StatuteVersion)
        .filter(StatuteVersion.code_node_id == code_node_id)
        .order_by(StatuteVersion.effective_date.desc())
        .all()
    )


def get_ancestors(db: Session, code_node: CodeNode) -> list[CodeNode]:
    """Root first. The depth cap and seen-set stop a bad parent link from
    looping forever."""
    chain: list[CodeNode] = []
    seen = {code_node.id}
    parent_id = code_node.parent_id
    while parent_id is not None and parent_id not in seen and len(chain) < 20:
        seen.add(parent_id)
        parent = db.get(CodeNode, parent_id)
        if parent is None:
            break
        chain.append(parent)
        parent_id = parent.parent_id
    return chain[::-1]


def get_same_citation(db: Session, node: CodeNode) -> list[dict]:
    """Other sections in the latest copy of the code with this one's number."""
    if node.node_type != "section":
        return []
    rows = (
        db.query(CodeNode, StatuteVersion.raw_text)
        .join(StatuteVersion, StatuteVersion.code_node_id == CodeNode.id)
        .filter(
            func.lower(CodeNode.citation).collate("C") == node.citation.lower(),
            CodeNode.jurisdiction_id == node.jurisdiction_id,
            CodeNode.node_type == "section",
            CodeNode.id != node.id,
            StatuteVersion.end_date.is_(None),
        )
        .order_by(CodeNode.sort_order)
        .limit(10)
    )
    same = []
    for other, text in rows:
        stated = stated_dates(other.heading, text)
        same.append({
            "id": other.id, "node_type": other.node_type, "citation": other.citation, "heading": other.heading,
            "stated_start": stated.starts, "stated_end": stated.ends,
        })
    return same


def _mentioned_laws(db: Session, node: CodeNode, text: str) -> list[dict]:
    """The laws this one's own words name (references.py), of those we hold."""
    names = mentioned(text, node.citation) if node.node_type == "section" else []
    if not names:
        return []
    held: dict[str, CodeNode] = {}
    for other in db.query(CodeNode).filter(func.lower(CodeNode.citation).collate("C").in_(names), CodeNode.id != node.id):
        held.setdefault(other.citation.lower(), other)
    return [_related(held[name], "references", "outgoing") for name in names if name in held]


def _related(node: CodeNode, edge_type: str, direction: str) -> dict:
    return {
        "id": node.id,
        "node_type": node.node_type,
        "citation": node.citation,
        "heading": node.heading,
        "edge_type": edge_type,
        "direction": direction,
    }


def get_related_laws(db: Session, node: CodeNode, text: str = "", limit: int = 50) -> list[dict]:
    """Laws this one mentions, then links that were stored by hand or by a loader (citation_edge)."""
    related = _mentioned_laws(db, node, text)
    code_node_id = node.id
    for direction, here, other in (
        ("outgoing", CitationEdge.from_node_id, CitationEdge.to_node_id),
        ("incoming", CitationEdge.to_node_id, CitationEdge.from_node_id),
    ):
        rows = (
            db.query(CodeNode, CitationEdge.edge_type)
            .join(CitationEdge, other == CodeNode.id)
            .filter(here == code_node_id)
            .order_by(CodeNode.citation)
            .limit(limit)
            .all()
        )
        known = {(r["id"], r["direction"]) for r in related}
        related += [_related(other, edge_type, direction) for other, edge_type in rows if (other.id, direction) not in known]
    return related
