"""Shared test fixtures. Every test here runs against a throwaway in-memory
sqlite database -- never the live Postgres database."""
import uuid
from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from drafting.models import Base, CodeNode, StatuteVersion


@pytest.fixture()
def engine():
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture()
def db(engine) -> Session:
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()


def make_code_node(db: Session, citation: str = "1 U.S.C. § 1") -> CodeNode:
    node = CodeNode(
        id=uuid.uuid4(),
        jurisdiction_id=uuid.uuid4(),
        node_type="section",
        citation=citation,
        heading="Test section",
    )
    db.add(node)
    db.flush()
    return node


def make_statute_version(
    db: Session,
    code_node: CodeNode,
    *,
    raw_text: str = "The statute text.",
    end_date: date | None = None,
    source_hash: str = "hash1",
) -> StatuteVersion:
    version = StatuteVersion(
        id=uuid.uuid4(),
        code_node_id=code_node.id,
        effective_date=date(2020, 1, 1),
        end_date=end_date,
        status="active",
        raw_text=raw_text,
        raw_format="text",
        source_hash=source_hash,
    )
    db.add(version)
    db.flush()
    return version
