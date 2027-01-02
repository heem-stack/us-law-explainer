from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes import coverage, jurisdiction, search, statute, topics
from app.services import meaning


@asynccontextmanager
async def _ready(_: FastAPI) -> AsyncIterator[None]:
    """Nothing is answered, /health included, until a search would be quick."""
    meaning.embed(["law"])
    yield


app = FastAPI(
    lifespan=_ready,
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
