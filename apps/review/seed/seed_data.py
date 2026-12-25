"""Local/offline seed data for the review tool's queues.

Run with `python -m seed.seed_data` from apps/review/. Only intended for a local
sqlite DATABASE_URL (see .env.example) -- it calls Base.metadata.create_all(),
which must never run against the shared Postgres instance (apps/api owns that
schema's migrations). Safe to re-run; it clears and reloads its own demo rows.
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings  # noqa: E402
from app.db import SessionLocal, engine  # noqa: E402
from app.models import (  # noqa: E402
    Base,
    CaseStatuteImpact,
    CodeNode,
    DemographicImpactAnnotation,
    Jurisdiction,
    PlainLanguageSummary,
    StatuteVersion,
)
from app.routers.disparity import load_seed_file  # noqa: E402


class RefusingToSeedNonSqliteDatabase(Exception):
    """Raised instead of running: this script deletes every row in several
    tables unconditionally (see main()) and must never run against a real
    database by a mistaken/leftover DATABASE_URL."""


def main() -> None:
    if not settings.database_url.startswith("sqlite"):
        raise RefusingToSeedNonSqliteDatabase(
            f"DATABASE_URL is {settings.database_url!r}, not a sqlite file. This script "
            "unconditionally deletes every jurisdiction/code_node/statute_version/"
            "plain_language_summary/case_statute_impact row before reseeding -- running it "
            "against a real database would destroy real data. Refusing to run. Point "
            "DATABASE_URL at a local sqlite file (see .env.example) to seed offline/dev data."
        )

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Reset demo rows only (idempotent re-run), never touch anything an editor
        # may have added by hand through the UI (their link to a demo law is cleared,
        # because the law itself is recreated with a new id).
        db.query(DemographicImpactAnnotation).filter(
            DemographicImpactAnnotation.added_by == "review-workstream-seed"
        ).delete()
        db.query(DemographicImpactAnnotation).update({DemographicImpactAnnotation.code_node_id: None})
        db.query(PlainLanguageSummary).delete()
        db.query(CaseStatuteImpact).delete()
        db.query(StatuteVersion).delete()
        db.query(CodeNode).delete()
        db.query(Jurisdiction).delete()
        db.commit()

        us = Jurisdiction(level="federal", name="United States", abbreviation="US")
        db.add(us)
        db.flush()

        node = CodeNode(
            jurisdiction_id=us.id,
            node_type="section",
            citation="18 U.S.C. § 1382",
            heading="Entering military, naval, or Coast Guard property",
            source_url="https://uscode.house.gov/view.xhtml?req=18+U.S.C.+1382",
        )
        db.add(node)
        db.flush()

        statute = StatuteVersion(
            code_node_id=node.id,
            effective_date=date(1948, 6, 25),
            status="active",
            raw_text=(
                "Whoever, within the jurisdiction of the United States, goes upon any "
                "military, naval, or Coast Guard reservation, post, fort, arsenal, yard, "
                "station, or installation, for any purpose prohibited by law or lawful "
                "regulation... shall be fined under this title or imprisoned not more "
                "than six months, or both."
            ),
            raw_format="uslm_xml",
            source_hash="demo-hash-0001",
        )
        db.add(statute)
        db.flush()

        # A law with no summary, so "Laws without a summary" has something to work on.
        county = CodeNode(
            jurisdiction_id=us.id,
            node_type="section",
            citation="1 U.S.C. § 2",
            heading="“County” as including “parish”, and so forth",
            source_url="https://uscode.house.gov/view.xhtml?req=1+U.S.C.+2",
        )
        db.add(county)
        db.flush()
        db.add(
            StatuteVersion(
                code_node_id=county.id,
                effective_date=date(1947, 7, 30),
                status="active",
                raw_text=(
                    "The word “county” includes a parish, or any other equivalent subdivision "
                    "of a State or Territory of the United States."
                ),
                raw_format="uslm_xml",
                source_hash="demo-hash-0002",
            )
        )

        # A draft awaiting human review -- deliberately a bit long/complex so the
        # live Flesch-Kincaid score in the queue shows it sitting outside the 4-6
        # band, demonstrating the "flag for rewrite, don't auto-reject" behavior.
        draft = PlainLanguageSummary(
            statute_version_id=statute.id,
            summary_text=(
                "It is illegal to enter a military, naval, or Coast Guard installation "
                "for a purpose that is prohibited by applicable law or lawful regulation, "
                "and a violation may result in a fine or imprisonment of up to six months."
            ),
            model_used="claude-sonnet-5-6 (demo draft, not a real ingestion run)",
            human_reviewed=False,
        )
        db.add(draft)

        # An AI-proposed case-statute candidate awaiting verification.
        candidate = CaseStatuteImpact(
            statute_version_id=statute.id,
            case_name="United States v. Albertini",
            case_citation="472 U.S. 675",
            court="Supreme Court of the United States",
            decision_date=date(1985, 6, 28),
            impact_type="upheld",
            verification_status="ai_candidate",
            notes=(
                "Demo candidate: drafting pipeline proposed this citation while "
                "cross-referencing 18 U.S.C. § 1382 against case law text. Not yet "
                "checked against CourtListener or reviewed by a human editor."
            ),
        )
        db.add(candidate)
        db.commit()

        count = load_seed_file(db, Path(__file__).parent / "disparity_seed.yaml")
        print(f"Seeded 1 jurisdiction, 2 code_nodes, 2 statute_versions, "
              f"1 plain_language_summary (unreviewed), 1 case_statute_impact "
              f"(ai_candidate), and {count} demographic_impact_annotation rows.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
