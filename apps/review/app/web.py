"""Shared page rendering for the review tool's routers."""
from pathlib import Path

from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

FIELD_LABELS = {
    "summary_text": "Summary",
    "finding_text": "Finding text",
    "source_name": "Source name",
    "source_url": "Source URL",
    "source_year": "Source year",
    "population_studied": "Population studied",
    "dimension": "Dimension",
    "case_name": "Case name",
    "case_citation": "Case citation",
    "court": "Court",
    "decision_date": "Decision date",
    "impact_type": "What the court did",
    "explanation": "What it means, for readers",
    "notes": "Notes",
    "added_by": "Added by",
    "code_node_id": "Law",
}


def error_messages(exc: ValidationError) -> list[str]:
    """Turn a pydantic error into sentences an editor can act on."""
    messages = []
    for error in exc.errors():
        field = str(error["loc"][-1]) if error["loc"] else ""
        label = FIELD_LABELS.get(field, field or "Entry")
        if error["type"] in {"missing", "string_too_short"}:
            messages.append(f"{label}: this is required.")
        else:
            messages.append(f"{label}: {error['msg'].removeprefix('Value error, ')}")
    return messages
