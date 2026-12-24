"""Curated disparity-dataset loader -- mvp-tech-spec.md §6.3 / §1.1.

MVP ships NO AI-generated disparity claims. This router is a simple
data-entry tool for editorial staff to add demographic_impact_annotation
records by hand, one at a time via a form, or in bulk from a reviewed
YAML/JSON file. source_name, source_url, source_year, and
population_studied are enforced as required at the Pydantic validation
layer (app/schemas.py), not left as merely-optional columns.
"""
import json
from pathlib import Path

import yaml
from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import DemographicImpactAnnotation
from app.schemas import DemographicAnnotationCreate

router = APIRouter(prefix="/review/disparity", tags=["disparity-loader"])
templates = Jinja2Templates(directory="app/templates")


@router.get("", response_class=HTMLResponse)
def list_annotations(request: Request, db: Session = Depends(get_db)):
    rows = db.execute(
        select(DemographicImpactAnnotation).order_by(DemographicImpactAnnotation.created_at.desc())
    ).scalars().all()
    return templates.TemplateResponse(request, "disparity_list.html", {"rows": rows})


@router.get("/new", response_class=HTMLResponse)
def new_form(request: Request):
    return templates.TemplateResponse(
        request, "disparity_form.html", {"errors": None, "values": {}}
    )


@router.post("/new")
def create_annotation(
    request: Request,
    dimension: str = Form(...),
    finding_text: str = Form(...),
    source_name: str = Form(...),
    source_url: str = Form(...),
    source_year: int = Form(...),
    population_studied: str = Form(...),
    added_by: str = Form(...),
    code_node_id: str = Form(""),
    db: Session = Depends(get_db),
):
    try:
        data = DemographicAnnotationCreate(
            dimension=dimension,
            finding_text=finding_text,
            source_name=source_name,
            source_url=source_url,
            source_year=source_year,
            population_studied=population_studied,
            added_by=added_by,
            code_node_id=code_node_id or None,
        )
    except ValidationError as exc:
        return templates.TemplateResponse(
            request,
            "disparity_form.html",
            {"errors": exc.errors(), "values": request.query_params},
            status_code=422,
        )

    row = DemographicImpactAnnotation(**data.model_dump())
    db.add(row)
    db.commit()
    return RedirectResponse(url="/review/disparity", status_code=303)


def _load_structured_entries(raw_bytes: bytes, filename: str) -> list[dict]:
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(422, f"File is not valid UTF-8 text: {exc}")

    try:
        if filename.endswith((".yaml", ".yml")):
            payload = yaml.safe_load(text)
        else:
            payload = json.loads(text)
    except yaml.YAMLError as exc:
        raise HTTPException(422, f"Could not parse file as YAML: {exc}")
    except json.JSONDecodeError as exc:
        raise HTTPException(422, f"Could not parse file as JSON: {exc}")

    if isinstance(payload, dict):
        payload = payload.get("entries", [])
    if not isinstance(payload, list):
        raise HTTPException(422, "Expected a list of entries (optionally under an 'entries' key)")
    return payload


@router.post("/import")
def import_annotations(file: UploadFile, db: Session = Depends(get_db)):
    """Bulk-import curated disparity entries from a reviewed YAML or JSON file.

    Each entry must still pass DemographicAnnotationCreate validation -- a
    malformed or incomplete entry fails the whole import with a clear error
    rather than silently skipping required-field checks for some rows.
    """
    raw = file.file.read()
    entries = _load_structured_entries(raw, file.filename or "")

    validated: list[DemographicAnnotationCreate] = []
    errors: list[dict] = []
    for i, entry in enumerate(entries):
        try:
            validated.append(DemographicAnnotationCreate(**entry))
        except ValidationError as exc:
            errors.append({"index": i, "entry": entry, "errors": exc.errors()})

    if errors:
        raise HTTPException(422, {"message": "One or more entries failed validation", "errors": errors})

    rows = [DemographicImpactAnnotation(**v.model_dump()) for v in validated]
    db.add_all(rows)
    db.commit()
    return {"imported": len(rows)}


def load_seed_file(db: Session, path: Path) -> int:
    """Used by seed/seed_data.py to load the demonstration entries at startup."""
    entries = _load_structured_entries(path.read_bytes(), path.name)
    rows = [DemographicImpactAnnotation(**DemographicAnnotationCreate(**e).model_dump()) for e in entries]
    db.add_all(rows)
    db.commit()
    return len(rows)
