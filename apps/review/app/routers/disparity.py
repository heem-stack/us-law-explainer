"""Curated disparity-dataset loader -- mvp-tech-spec.md §6.3 / §1.1.

MVP ships NO AI-generated disparity claims. This router is a data-entry tool
for editorial staff to add, correct and remove demographic_impact_annotation
records by hand, one at a time via a form, or in bulk from a reviewed
YAML/JSON file. source_name, source_url, source_year, and population_studied
are enforced as required at the Pydantic validation layer (app/schemas.py).

The public site looks entries up by law, so one that is not linked to a law is
never shown; the list flags those.
"""
import json
from pathlib import Path
from typing import get_args
from uuid import UUID

import yaml
from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import current_reviewer
from app.db import get_db
from app.models import CodeNode, DemographicImpactAnnotation
from app.schemas import DIMENSIONS, DemographicAnnotationCreate
from app.services.citations import CitationNotResolved, resolve_law
from app.web import error_messages, templates

router = APIRouter(prefix="/review/disparity", tags=["disparity-loader"])

MAX_IMPORT_BYTES = 2_000_000


class ImportFileError(Exception):
    """The uploaded file could not be read as a list of entries."""


def _entry_fields(
    dimension: str = Form(""),
    finding_text: str = Form(""),
    source_name: str = Form(""),
    source_url: str = Form(""),
    source_year: str = Form(""),
    population_studied: str = Form(""),
    citation: str = Form(""),
    code_node_id: str = Form(""),
) -> dict[str, str]:
    """Every field as plain text, so a mistake can be shown next to what was typed."""
    return locals()


def _form_page(request: Request, values: dict, *, row_id: UUID | None = None, status_code: int = 200, **context):
    return templates.TemplateResponse(
        request,
        "disparity_form.html",
        {"values": values, "row_id": row_id, "dimensions": get_args(DIMENSIONS), **context},
        status_code=status_code,
    )


def _validate(db: Session, values: dict, added_by: str, linked_to: CodeNode | None = None):
    """Returns (entry, errors, candidates); entry is None when there are errors."""
    errors, candidates = [], []
    code_node_id = None
    citation = values["citation"].strip()
    if citation:
        # On an edit, an untouched citation keeps its law even if others share it.
        chosen = values["code_node_id"]
        if not chosen and linked_to is not None and citation == linked_to.citation:
            chosen = str(linked_to.id)
        try:
            code_node_id = resolve_law(db, citation, chosen).id
        except CitationNotResolved as exc:
            errors.append(str(exc))
            candidates = exc.candidates
    try:
        entry = DemographicAnnotationCreate(**{**values, "code_node_id": code_node_id, "added_by": added_by})
    except ValidationError as exc:
        errors += error_messages(exc)
    return (None if errors else entry), errors, candidates


def _get_row(db: Session, row_id: UUID) -> DemographicImpactAnnotation:
    row = db.get(DemographicImpactAnnotation, row_id)
    if row is None:
        raise HTTPException(404, "That disparity entry does not exist. It may have been deleted.")
    return row


@router.get("", response_class=HTMLResponse)
def list_annotations(request: Request, db: Session = Depends(get_db)):
    rows = db.execute(
        select(DemographicImpactAnnotation, CodeNode.citation)
        .outerjoin(CodeNode, DemographicImpactAnnotation.code_node_id == CodeNode.id)
        .order_by(DemographicImpactAnnotation.created_at.desc(), DemographicImpactAnnotation.id)
    ).all()
    return templates.TemplateResponse(request, "disparity_list.html", {"rows": rows})


@router.get("/new", response_class=HTMLResponse)
def new_form(request: Request):
    return _form_page(request, {})


@router.post("/new")
def create_annotation(
    request: Request,
    values: dict = Depends(_entry_fields),
    reviewer: str = Depends(current_reviewer),
    db: Session = Depends(get_db),
):
    entry, errors, candidates = _validate(db, values, reviewer)
    if entry is None:
        return _form_page(request, values, errors=errors, candidates=candidates, status_code=422)
    db.add(DemographicImpactAnnotation(**entry.model_dump()))
    db.commit()
    return RedirectResponse(url="/review/disparity", status_code=303)


@router.get("/{row_id}/edit", response_class=HTMLResponse)
def edit_form(row_id: UUID, request: Request, db: Session = Depends(get_db)):
    row = _get_row(db, row_id)
    law = db.get(CodeNode, row.code_node_id) if row.code_node_id else None
    values = {
        name: getattr(row, name)
        for name in ("dimension", "finding_text", "source_name", "source_url", "source_year", "population_studied")
    }
    return _form_page(request, {**values, "citation": law.citation if law else ""}, row_id=row_id)


@router.post("/{row_id}/edit")
def edit_annotation(
    row_id: UUID,
    request: Request,
    values: dict = Depends(_entry_fields),
    db: Session = Depends(get_db),
):
    row = _get_row(db, row_id)
    law = db.get(CodeNode, row.code_node_id) if row.code_node_id else None
    entry, errors, candidates = _validate(db, values, row.added_by, linked_to=law)
    if entry is None:
        return _form_page(request, values, row_id=row_id, errors=errors, candidates=candidates, status_code=422)
    for name, value in entry.model_dump().items():
        setattr(row, name, value)
    db.commit()
    return RedirectResponse(url="/review/disparity", status_code=303)


@router.get("/{row_id}/delete", response_class=HTMLResponse)
def confirm_delete(row_id: UUID, request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(request, "disparity_delete.html", {"row": _get_row(db, row_id)})


@router.post("/{row_id}/delete")
def delete_annotation(row_id: UUID, db: Session = Depends(get_db)):
    db.delete(_get_row(db, row_id))
    db.commit()
    return RedirectResponse(url="/review/disparity", status_code=303)


def _load_structured_entries(raw_bytes: bytes, filename: str) -> list:
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ImportFileError("The file is not UTF-8 text.") from exc

    try:
        if filename.lower().endswith((".yaml", ".yml")):
            payload = yaml.safe_load(text)
        else:
            payload = json.loads(text)
    except yaml.YAMLError as exc:
        raise ImportFileError(f"The file is not valid YAML: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ImportFileError(f"The file is not valid JSON: {exc}") from exc

    if isinstance(payload, dict):
        payload = payload.get("entries")
    if not isinstance(payload, list):
        raise ImportFileError("The file must hold a list of entries, optionally under an 'entries' key.")
    if not payload:
        raise ImportFileError("The file has no entries.")
    return payload


def _validate_import_entry(db: Session, raw, added_by: str) -> tuple[DemographicAnnotationCreate | None, list[str]]:
    if not isinstance(raw, dict):
        return None, ["this is not a set of named fields."]
    try:
        entry = DemographicAnnotationCreate(**{**raw, "added_by": added_by})
    except ValidationError as exc:
        return None, error_messages(exc)
    if raw.get("citation"):
        try:
            entry.code_node_id = resolve_law(db, str(raw["citation"]), str(entry.code_node_id or "")).id
        except CitationNotResolved as exc:
            hint = " Add its code_node_id to the entry." if exc.candidates else ""
            return None, [f"{exc}{hint}"]
    elif entry.code_node_id and db.get(CodeNode, entry.code_node_id) is None:
        return None, ["Law: no law here has that code_node_id."]
    return entry, []


@router.post("/import", response_class=HTMLResponse)
def import_annotations(
    request: Request,
    file: UploadFile,
    reviewer: str = Depends(current_reviewer),
    db: Session = Depends(get_db),
):
    """Bulk-import curated disparity entries from a reviewed YAML or JSON file.

    All or nothing: one bad entry fails the whole import, and the result page
    lists every problem found.
    """

    def result(status_code: int = 200, **context):
        return templates.TemplateResponse(
            request, "disparity_import_result.html", {"filename": file.filename, **context}, status_code=status_code
        )

    raw = file.file.read(MAX_IMPORT_BYTES + 1)
    if len(raw) > MAX_IMPORT_BYTES:
        return result(422, problems=["The file is too large (limit 2 MB)."])
    try:
        raw_entries = _load_structured_entries(raw, file.filename or "")
    except ImportFileError as exc:
        return result(422, problems=[str(exc)])

    entries, problems = [], []
    for number, raw_entry in enumerate(raw_entries, start=1):
        entry, errors = _validate_import_entry(db, raw_entry, reviewer)
        problems += [f"Entry {number}: {error}" for error in errors]
        entries.append(entry)
    if problems:
        return result(422, problems=problems)

    db.add_all(DemographicImpactAnnotation(**entry.model_dump()) for entry in entries)
    db.commit()
    return result(imported=len(entries), unlinked=sum(entry.code_node_id is None for entry in entries))


def load_seed_file(db: Session, path: Path) -> int:
    """Used by seed/seed_data.py to load the demonstration entries."""
    entries = _load_structured_entries(path.read_bytes(), path.name)
    db.add_all(DemographicImpactAnnotation(**DemographicAnnotationCreate(**e).model_dump()) for e in entries)
    db.commit()
    return len(entries)
