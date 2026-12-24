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
    return create_engine(url)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)
