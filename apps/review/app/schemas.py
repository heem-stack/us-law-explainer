from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

IMPACT_TYPES = Literal["struck_down_whole", "struck_down_in_part", "upheld", "narrowed"]
DIMENSIONS = Literal["race", "ethnicity", "gender", "age", "geography"]


class PlainLanguageReviewAction(BaseModel):
    """Body for approving/rejecting/editing a plain_language_summary row."""

    summary_text: str = Field(..., min_length=1)
    decision: Literal["approve", "reject", "save_edit"]
    reviewed_by: str = Field(..., min_length=1)


class CaseStatuteImpactReviewAction(BaseModel):
    """Body for human sign-off on a case_statute_impact row.

    Only this action, and only with decision="verify", may set
    verification_status = 'human_verified'. There is no other code path to that state.
    """

    decision: Literal["verify", "reject"]
    reviewed_by: str = Field(..., min_length=1)
    notes: str | None = None


class DemographicAnnotationCreate(BaseModel):
    """Curated disparity entry. Every field here is required: this is hand-curated
    editorial data, never an AI-generated claim (mvp-tech-spec.md §6.3 / §1.2).
    """

    code_node_id: str | None = None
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
