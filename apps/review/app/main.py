"""Internal editorial review tool for the US Law Explainer (apps/review).

Not the public-facing product. Four areas:
  /review/plain-language     -- approve/edit plain-language summaries (§6.1)
  /review/missing-summaries  -- laws with no summary yet: write one or draft one (§6.1)
  /review/legal-status       -- verify, or add by hand, case-statute links (§6.2)
  /review/disparity          -- curate hand-entered disparity data (§6.3)

This process is the only place allowed to flip human_reviewed -> true or
verification_status -> 'human_verified'. The public API (apps/api) must
independently filter on those same columns -- this tool does not replace
that enforcement, it is the other half of it (mvp-tech-spec.md §8).
"""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.auth import check_configuration, require_login
from app.routers import disparity, legal_status, missing_summaries, plain_language
from app.web import templates

check_configuration()

app = FastAPI(
    title="US Law Explainer -- Editorial Review Tool",
    description=(
        "Internal tool only. Legal-information platform, not a source of "
        "individualized legal advice -- every row here either gets a human "
        "sign-off before publication or never publishes."
    ),
)
app.middleware("http")(require_login)

app.include_router(plain_language.router)
app.include_router(missing_summaries.router)
app.include_router(legal_status.router)
app.include_router(disparity.router)


@app.exception_handler(StarletteHTTPException)
def http_error_page(request: Request, exc: StarletteHTTPException):
    return templates.TemplateResponse(
        request, "error.html", {"message": exc.detail}, status_code=exc.status_code, headers=exc.headers
    )


@app.exception_handler(RequestValidationError)
def invalid_request_page(request: Request, exc: RequestValidationError):
    return templates.TemplateResponse(
        request,
        "error.html",
        {"message": "That address or form was not valid. Nothing was saved."},
        status_code=422,
    )


@app.get("/")
def root():
    return RedirectResponse(url="/review/plain-language")


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
