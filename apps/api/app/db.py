from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(settings.database_url, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


# The API only reads. Without a transaction, a request saves the network trips
# that BEGIN and ROLLBACK would each take.
_reader = engine.execution_options(isolation_level="AUTOCOMMIT")


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal(bind=_reader)
    try:
        yield db
    finally:
        db.close()
