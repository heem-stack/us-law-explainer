"""Engine/session construction, separated from drafting.models so tests can
point at a throwaway sqlite file instead of the real POSTGRES_DATABASE_URL
(never live data in tests -- see tests/conftest.py)."""
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from drafting.config import settings


def make_engine(database_url: str | None = None) -> Engine:
    url = database_url or settings.postgres_database_url
    if not url:
        raise RuntimeError(
            "No database configured. Set POSTGRES_DATABASE_URL in the repo's .env."
        )
    # Repo convention (every other package's .env) writes bare "postgresql://",
    # matching psycopg2 (apps/review's own driver choice -- see its .env.example).
    # Newer SQLAlchemy defaults a driverless "postgresql://" URL to the psycopg
    # (v3) dialect if nothing picks a driver explicitly, which isn't installed
    # here -- pin it to psycopg2 instead of silently requiring a second driver.
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return create_engine(url)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)
