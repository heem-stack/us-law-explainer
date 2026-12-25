"""Remove what scripts/seed.py put in a database, and nothing else.

Prints what it would delete. Add --apply to delete it, in one transaction:

    python scripts/remove_seed_data.py
    python scripts/remove_seed_data.py --apply

Seed rows are recognised by marks real data never has: a source_hash starting
"fakehash-", and added_by "editorial-staff-seed". A law that has since been
ingested for real keeps its real text; only the seeded version goes. A seeded
version that carries someone's real review work is left alone and reported.
"""

import sys

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import SessionLocal, engine
from app.models import (
    CaseStatuteImpact,
    CitationEdge,
    CodeNode,
    DemographicImpactAnnotation,
    LawCoverage,
    LawSource,
    PlainLanguageSummary,
    StatuteVersion,
)

SEED_SOURCE_ID = "seed-example-edition"
SEED_REVIEWERS = {None, "editor-jane-doe", "legal-editor-sam-lee"}


def remove_seed_data(db: Session) -> list[str]:
    """Deletes inside the caller's transaction and says what it did. The
    caller decides whether to commit."""
    log: list[str] = []

    for finding in db.query(DemographicImpactAnnotation).filter_by(added_by="editorial-staff-seed"):
        log.append(f"disparity finding: {finding.finding_text[:70]}")
        db.delete(finding)

    emptied: list[CodeNode] = []
    versions = db.query(StatuteVersion).filter(StatuteVersion.source_hash.like("fakehash-%")).all()
    for version in versions:
        node = db.get(CodeNode, version.code_node_id)
        attached = [
            *db.query(PlainLanguageSummary).filter_by(statute_version_id=version.id),
            *db.query(CaseStatuteImpact).filter_by(statute_version_id=version.id),
        ]
        if any(row.reviewed_by not in SEED_REVIEWERS for row in attached):
            log.append(f"KEPT, has real review work attached: {node.citation} ({version.source_hash})")
            continue
        for row in attached:
            kind = "summary" if isinstance(row, PlainLanguageSummary) else f"court ruling {row.case_name}"
            log.append(f"{kind} on {node.citation}")
            db.delete(row)
        db.flush()
        log.append(f"text of {node.citation} ({version.source_hash})")
        db.delete(version)
        if node not in emptied:  # a law can have two seeded versions
            emptied.append(node)
    db.flush()

    # The one seeded citation link joins two seeded laws and is not real.
    seeded_ids = [node.id for node in emptied]
    for edge in db.query(CitationEdge).filter(
        CitationEdge.from_node_id.in_(seeded_ids), CitationEdge.to_node_id.in_(seeded_ids)
    ):
        log.append("citation link between two seeded laws")
        db.delete(edge)
    db.flush()

    # Then the code entries left with nothing in them, and their empty parents.
    for node in emptied:
        while node is not None and _is_unused(db, node):
            parent = db.get(CodeNode, node.parent_id) if node.parent_id else None
            log.append(f"empty code entry {node.citation}")
            db.delete(node)
            db.flush()
            node = parent

    # Coverage lines that name the made-up source, and then the source.
    for row in db.query(LawCoverage).filter_by(source_id=SEED_SOURCE_ID):
        log.append(f"coverage line for {row.jurisdiction_name} {row.corpus}")
        db.delete(row)
    db.flush()
    source = db.get(LawSource, SEED_SOURCE_ID)
    if source and not db.query(db.query(StatuteVersion).filter_by(source_id=source.id).exists()).scalar():
        log.append(f"source {source.name}")
        db.delete(source)
    db.flush()
    return log


def _is_unused(db: Session, node: CodeNode) -> bool:
    return not any(
        db.query(query.exists()).scalar()
        for query in (
            db.query(StatuteVersion).filter_by(code_node_id=node.id),
            db.query(CodeNode).filter_by(parent_id=node.id),
            db.query(DemographicImpactAnnotation).filter_by(code_node_id=node.id),
            db.query(CitationEdge).filter(
                or_(CitationEdge.from_node_id == node.id, CitationEdge.to_node_id == node.id)
            ),
        )
    )


def main() -> None:
    apply = "--apply" in sys.argv[1:]
    print(f"Database: {engine.url.render_as_string(hide_password=True)}")
    with SessionLocal() as db:
        log = remove_seed_data(db)
        print("\n".join(log) or "No seed data found.")
        if apply:
            db.commit()
            print("Deleted.")
        else:
            db.rollback()
            print("Nothing was deleted. Run again with --apply to delete the rows above.")


if __name__ == "__main__":
    main()
