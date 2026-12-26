from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes import coverage, jurisdiction, search, statute, topics

app = FastAPI(
    title="US Law Explainer API",
    description="Schema, migrations, and REST API for federal + state statute data.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(search.router)
app.include_router(coverage.router)
app.include_router(jurisdiction.router)
app.include_router(statute.router)
app.include_router(topics.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
