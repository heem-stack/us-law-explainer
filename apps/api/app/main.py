from fastapi import FastAPI

from app.routes import jurisdiction, search, statute

app = FastAPI(
    title="US Law Explainer API",
    description="Schema, migrations, and REST API for federal + state statute data.",
)

app.include_router(search.router)
app.include_router(jurisdiction.router)
app.include_router(statute.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
