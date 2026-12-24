"""Internal editorial review tool for the US Law Explainer (apps/review).

Not the public-facing product. Three queues:
  /review/plain-language  -- approve/edit plain-language summaries (§6.1)
  /review/legal-status    -- verify AI-proposed case-statute links (§6.2)
  /review/disparity       -- curate hand-entered disparity data (§6.3)

This process is the only place allowed to flip human_reviewed -> true or
verification_status -> 'human_verified'. The public API (apps/api) must
independently filter on those same columns -- this tool does not replace
that enforcement, it is the other half of it (mvp-tech-spec.md §8).
"""
from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from app.routers import disparity, legal_status, plain_language

app = FastAPI(
    title="US Law Explainer -- Editorial Review Tool",
    description=(
        "Internal tool only. Legal-information platform, not a source of "
        "individualized legal advice -- every row here either gets a human "
        "sign-off before publication or never publishes."
    ),
)

app.include_router(plain_language.router)
app.include_router(legal_status.router)
app.include_router(disparity.router)


@app.get("/")
def root():
    return RedirectResponse(url="/review/plain-language")


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
