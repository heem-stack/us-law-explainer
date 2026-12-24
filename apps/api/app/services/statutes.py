"""Statute lookup, with the API-layer enforcement rule from tech spec §8:

    'The API layer -- not just the UI -- must filter on
    human_reviewed = true / verification_status = human_verified.
    Never trust the frontend alone to hide unreviewed content.'

Every read path in this module applies that filter before data leaves the
service layer, so no route can accidentally bypass it.
"""

import uuid

from sqlalchemy.orm import Session

from app.models import CaseStatuteImpact, DemographicImpactAnnotation, PlainLanguageSummary, StatuteVersion


def get_current_statute_version(db: Session, code_node_id: uuid.UUID) -> StatuteVersion | None:
    """The current ('on the books') version: end_date is null, else most
    recently effective version for this code node."""
    return (
        db.query(StatuteVersion)
        .filter(StatuteVersion.code_node_id == code_node_id)
        .order_by(StatuteVersion.end_date.is_(None).desc(), StatuteVersion.effective_date.desc())
        .first()
    )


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


def get_verified_judicial_treatment(db: Session, statute_version_id: uuid.UUID) -> list[CaseStatuteImpact]:
    """HARD RULE: only verification_status = 'human_verified' rows are ever
    returned -- this is what lets a statute be simultaneously 'on the books'
    (statute_version.status) and 'struck down by a court' (this table) without
    ever exposing an unverified AI candidate as if it were settled fact."""
    return (
        db.query(CaseStatuteImpact)
        .filter(
            CaseStatuteImpact.statute_version_id == statute_version_id,
            CaseStatuteImpact.verification_status == "human_verified",
        )
        .order_by(CaseStatuteImpact.decision_date.desc())
        .all()
    )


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
