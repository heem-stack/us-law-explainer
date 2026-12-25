from sqlalchemy import Boolean, Date, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class LawSource(Base):
    """A published source of law text. `attribution` must be shown wherever
    its text is shown when it is not null."""

    __tablename__ = "law_source"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    publisher: Mapped[str] = mapped_column(Text, nullable=False)
    is_official: Mapped[bool] = mapped_column(Boolean, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    license: Mapped[str] = mapped_column(Text, nullable=False)
    attribution: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieved_on: Mapped[object | None] = mapped_column(Date, nullable=True)
    currency_note: Mapped[str | None] = mapped_column(Text, nullable=True)
