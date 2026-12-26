from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.config import settings

# Against the shared database, a connection is closed when its page is done. The
# tool is used now and then, and an open connection would keep both it and the
# database from going to sleep, which costs money.
options = {"connect_args": {"check_same_thread": False}} if settings.is_sqlite else {"poolclass": NullPool}
engine = create_engine(settings.database_url, future=True, **options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
