from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

DIMENSIONS = Literal["race", "ethnicity", "gender", "age", "geography"]
IMPACT_TYPES = Literal["struck_down_whole", "struck_down_in_part", "upheld", "narrowed"]


class SummaryText(BaseModel):
    """Summary text an editor saves, approves or writes from scratch."""

    model_config = ConfigDict(str_strip_whitespace=True)

    summary_text: str = Field(..., min_length=1)


class CaseCandidateCreate(BaseModel):
    """A court case an editor adds by hand. It always starts as an unverified
    candidate; only app/routers/legal_status.py can mark it human_verified."""

    model_config = ConfigDict(str_strip_whitespace=True)

    case_name: str = Field(..., min_length=1)
    case_citation: str = Field(..., min_length=1)
    court: str = Field(..., min_length=1)
    decision_date: date
    impact_type: IMPACT_TYPES
    explanation: str = Field(..., min_length=1)
    notes: str = ""

    @field_validator("decision_date")
    @classmethod
    def _not_in_the_future(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("a decision date cannot be in the future")
        return v


class DemographicAnnotationCreate(BaseModel):
    """Curated disparity entry. Every field here is required: this is hand-curated
    editorial data, never an AI-generated claim (mvp-tech-spec.md §6.3 / §1.2).
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    code_node_id: UUID | None = None
    dimension: DIMENSIONS
    finding_text: str = Field(..., min_length=1)
    source_name: str = Field(..., min_length=1)
    source_url: str = Field(..., min_length=1)
    source_year: int = Field(..., ge=1776, le=2100)
    population_studied: str = Field(..., min_length=1)
    added_by: str = Field(..., min_length=1)

    @field_validator("source_url")
    @classmethod
    def _url_looks_like_a_url(cls, v: str) -> str:
        if not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError("source_url must be an absolute http(s) URL so editors and readers can verify it")
        return v
