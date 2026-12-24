import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class JurisdictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    level: str
    name: str
    abbreviation: str | None
    parent_id: uuid.UUID | None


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
    reviewed_by: str | None
    reviewed_at: datetime | None


class CaseStatuteImpactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_name: str
    case_citation: str
    court: str
    decision_date: date
    impact_type: str
    courtlistener_id: str | None
    reviewed_by: str | None
    reviewed_at: datetime | None
    notes: str | None


class DemographicImpactAnnotationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dimension: str
    finding_text: str
    source_name: str
    source_url: str
    source_year: int
    population_studied: str


class StatuteVersionSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    effective_date: date
    end_date: date | None
    status: str
    raw_text: str
    raw_format: str
    ingested_at: datetime


class StatuteDetailOut(BaseModel):
    """GET /statute/:id response.

    Legal-status badge and disparity panel are carried as separate fields,
    never merged into one field or score -- mirrors the tech-spec §9 hard
    requirement that fact (court holding) and characterization (curated
    statistic) stay visually/structurally distinct downstream.
    """

    id: uuid.UUID
    code_node: CodeNodeOut
    current_version: StatuteVersionSummaryOut
    plain_language_summary: PlainLanguageSummaryOut | None
    judicial_treatment: list[CaseStatuteImpactOut]
    demographic_impact_annotations: list[DemographicImpactAnnotationOut]


class StatuteHistoryEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    effective_date: date
    end_date: date | None
    status: str
    source_hash: str
    ingested_at: datetime


class SearchResultOut(BaseModel):
    statute_version_id: uuid.UUID
    code_node: CodeNodeOut
    citation: str
    heading: str | None
    snippet: str | None
    plain_language_summary: str | None
    score: float


class SearchResponseOut(BaseModel):
    query: str
    results: list[SearchResultOut]


class CodeTreeNodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    node_type: str
    citation: str
    heading: str | None
    sort_order: int | None
    children: list["CodeTreeNodeOut"] = []


CodeTreeNodeOut.model_rebuild()
