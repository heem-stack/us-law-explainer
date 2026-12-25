"""Find the law an editor means from the citation they typed."""
import re
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from app.models import CodeNode, Jurisdiction, StatuteVersion

MAX_CANDIDATES = 10

_USC_RE = re.compile(r"^(\d+[A-Za-z]?)\s*U\.?\s*S\.?\s*C\.?(?:\s+|(?=§)|(?=\d))(?:§+|sec(?:tion|\.)?)?\s*(\d\S*)$", re.I)


@dataclass
class Candidate:
    node: CodeNode
    jurisdiction: str


class CitationNotResolved(Exception):
    """No law, or more than one, matches. `candidates` holds the ones to choose from."""

    def __init__(self, message: str, candidates: list[Candidate] | None = None):
        super().__init__(message)
        self.candidates = candidates or []


def normalize(citation: str) -> str:
    """'18 usc 1382' and '18 U.S.C. §1382' both become '18 U.S.C. § 1382'."""
    text = " ".join(citation.split())
    usc = _USC_RE.match(text)
    if usc:
        return f"{usc.group(1)} U.S.C. § {usc.group(2)}"
    return re.sub(r"§\s*(?=[^\s§])", "§ ", text)


def resolve_law(db: Session, citation: str, chosen_id: str = "") -> CodeNode:
    """The one law matching `citation`, or `chosen_id` when it is among the matches."""
    typed = " ".join(citation.split())
    rows = db.execute(
        select(CodeNode, Jurisdiction.name)
        .join(Jurisdiction, CodeNode.jurisdiction_id == Jurisdiction.id)
        .where(func.lower(CodeNode.citation).in_({typed.lower(), normalize(typed).lower()}))
        .order_by(Jurisdiction.name, CodeNode.id)
        .limit(MAX_CANDIDATES + 1)
    ).all()

    if not rows:
        raise CitationNotResolved(f'No law here has the citation "{typed}". Check it against the laws list.')
    if len(rows) == 1:
        return rows[0][0]
    for node, _ in rows:
        if str(node.id) == chosen_id:
            return node
    raise CitationNotResolved(
        f'More than one law has the citation "{typed}". Choose the one you mean.',
        [Candidate(node, name) for node, name in rows[:MAX_CANDIDATES]],
    )


def current_version(db: Session, code_node_id: uuid.UUID) -> StatuteVersion | None:
    """The version the public site shows: still in force, else the most recent."""
    return db.execute(
        select(StatuteVersion)
        .options(load_only(StatuteVersion.id))
        .where(StatuteVersion.code_node_id == code_node_id)
        .order_by(StatuteVersion.end_date.is_(None).desc(), StatuteVersion.effective_date.desc())
        .limit(1)
    ).scalar_one_or_none()
