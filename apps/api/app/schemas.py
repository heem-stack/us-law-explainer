import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class JurisdictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    level: str
    name: str
    abbreviation: str | None
    parent_id: uuid.UUID | None


class JurisdictionListOut(JurisdictionOut):
    # False means nothing is loaded for this jurisdiction yet, so a client
    # can say so up front instead of sending people to an empty page.
    has_laws: bool


class CodeNodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    jurisdiction_id: uuid.UUID
    node_type: str
    parent_id: uuid.UUID | None
    citation: str
    heading: str | None
    sort_order: int | None
    source_url: str | None


class PlainLanguageSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    summary_text: str
    reading_grade_level: float | None
    model_used: str
    reviewed_at: datetime | None


class CaseStatuteImpactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_name: str
    case_citation: str
    court: str
    decision_date: date
    impact_type: str
    explanation: str | None
    courtlistener_id: str | None
    reviewed_at: datetime | None
    # False when the ruling was recorded against an earlier text of this law.
    # The ruling must still be shown: re-ingesting a law creates a new version
    # row, and a strike-down must not silently disappear when that happens.
    applies_to_current_version: bool


class DemographicImpactAnnotationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dimension: str
    finding_text: str
    source_name: str
    source_url: str
    source_year: int
    population_studied: str


class LawSourceOut(BaseModel):
    """Where a text came from. `attribution` must be shown with the text."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    publisher: str
    is_official: bool
    url: str
    attribution: str | None
    retrieved_on: date | None
    currency_note: str | None


# 'as_of_copy' means effective_date is only the day the text was copied. It
# must never be shown as the day a law took effect.
DateBasis = Literal["source", "as_of_copy"]


class StatuteVersionSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    effective_date: date
    effective_date_basis: DateBasis
    end_date: date | None
    # 'absent_from_source': the newest copy of the code no longer has this
    # law. Nobody told us it was repealed, so do not say so.
    end_reason: str | None
    status: str
    raw_text: str
    raw_format: str
    ingested_at: datetime
    source: LawSourceOut | None
    # The day the law's own words say it starts or stops applying (services/in_force.py).
    stated_start: date | None = None
    stated_end: date | None = None


class CodeNodeLinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    node_type: str
    citation: str
    heading: str | None


class RelatedLawOut(CodeNodeLinkOut):
    edge_type: str
    direction: Literal["outgoing", "incoming"]


class SameCitationOut(CodeNodeLinkOut):
    stated_start: date | None
    stated_end: date | None


class StatuteDetailOut(BaseModel):
    """GET /statute/:id response.

    Legal-status badge and disparity panel are carried as separate fields,
    never merged into one field or score -- mirrors the tech-spec §9 hard
    requirement that fact (court holding) and characterization (curated
    statistic) stay visually/structurally distinct downstream.
    """

    id: uuid.UUID
    code_node: CodeNodeOut
    jurisdiction: JurisdictionOut
    # Root first, not including this node.
    ancestors: list[CodeNodeLinkOut]
    # Null for a title or chapter, which holds other laws but no text itself.
    current_version: StatuteVersionSummaryOut | None
    # True unless the caller asked for an earlier version by id.
    is_current: bool
    plain_language_summary: PlainLanguageSummaryOut | None
    judicial_treatment: list[CaseStatuteImpactOut]
    demographic_impact_annotations: list[DemographicImpactAnnotationOut]
    related_laws: list[RelatedLawOut]
    # Other sections printed under this very number: the words before or after a
    # change that is on its way, or two laws that were given one number.
    same_citation: list[SameCitationOut] = []


class StatuteHistoryEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    effective_date: date
    effective_date_basis: DateBasis
    end_date: date | None
    status: str
    source_hash: str
    ingested_at: datetime


class SearchResultOut(BaseModel):
    statute_version_id: uuid.UUID
    code_node: CodeNodeOut
    jurisdiction: JurisdictionOut
    status: str
    stated_start: date | None = None
    stated_end: date | None = None
    judicial_treatment: list[CaseStatuteImpactOut]
    citation: str
    heading: str | None
    snippet: str | None
    # The credit the source of `snippet` requires, if any.
    attribution: str | None
    plain_language_summary: str | None
    score: float


class SearchResponseOut(BaseModel):
    query: str
    # The query with its typing slips mended, when that is what was searched.
    searched_for: str | None = None
    # The state (or "United States") the query itself names. Without the
    # `jurisdiction` parameter, only its laws were searched.
    named_place: str | None = None
    results: list[SearchResultOut]
    has_more: bool


class CodeTreeNodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    node_type: str
    citation: str
    heading: str | None
    sort_order: int | None
    has_children: bool
    children: list["CodeTreeNodeOut"] = []


CodeTreeNodeOut.model_rebuild()
