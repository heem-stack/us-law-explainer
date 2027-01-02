"""Seed the database with a handful of realistic fake statutes for local API testing.

Not real ingested data -- this exists so the API, search, and enforcement
rules are independently testable before the federal/state ingestion
workstreams land real content. It includes made-up laws, a made-up court
ruling and a made-up disparity finding, all marked as already reviewed, so it
only runs against a database on this machine. Migration 0005 took it out of
the production database, which it reached once. Run with:

    python scripts/seed.py
"""

import sys
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.db import SessionLocal, engine
from app.models import (
    CaseStatuteImpact,
    CitationEdge,
    CodeNode,
    DemographicImpactAnnotation,
    Jurisdiction,
    LawCoverage,
    LawSource,
    PlainLanguageSummary,
    StatuteVersion,
)

SEED_SOURCE_ID = "seed-example-edition"


def refuse_shared_database(host: str | None) -> None:
    # No host means a local Unix socket.
    if host not in (None, "", "localhost", "127.0.0.1", "::1"):
        sys.exit(f"Refusing to load made-up laws into {host}. scripts/seed.py is for a local database only.")


def _add_browsing_cases(db: Session, jurisdiction: Jurisdiction) -> None:
    """Made-up laws for the page states real data will have: no summary,
    several versions, a ruling about an older version, and more sections in
    one chapter than fit on a page, copied from a source that must be credited.
    Only § 1 comes with its own dates."""
    db.add(
        LawSource(
            id=SEED_SOURCE_ID, name="Example Code, made-up edition", publisher="Example Publisher", is_official=False,
            url="https://example.org/code", license="CC BY 4.0",
            attribution="Example Code, made-up edition, by Example Publisher (CC BY 4.0).",
            retrieved_on=date(2026, 10, 1), currency_note="Current through the made-up 2026 session.",
        )
    )
    db.flush()
    title = CodeNode(
        jurisdiction_id=jurisdiction.id, node_type="title", citation="Cal. Example Code", heading="Example Code", sort_order=2
    )
    db.add(title)
    db.flush()
    chapter = CodeNode(
        jurisdiction_id=jurisdiction.id, node_type="chapter", parent_id=title.id,
        citation="Cal. Example Code ch. 1", heading="School attendance", sort_order=1,
    )
    db.add(chapter)
    db.flush()
    for i in range(1, 121):
        section = CodeNode(
            jurisdiction_id=jurisdiction.id, node_type="section", parent_id=chapter.id,
            citation=f"Cal. Example Code § {i}", section_number=str(i), heading=f"Example section {i}", sort_order=i,
        )
        db.add(section)
        db.flush()
        current = StatuteVersion(
            code_node_id=section.id, effective_date=date(2020, 7, 1), status="active", raw_format="state_xml",
            raw_text=f"[Made-up text.] Rule {i}. " + "A student shall attend school on every school day. " * 12,
            source_hash=f"fakehash-ca-example-{i}-v2", source_id=SEED_SOURCE_ID,
            effective_date_basis="source" if i == 1 else "as_of_copy",
        )
        db.add(current)
        if i == 1:
            earlier = StatuteVersion(
                code_node_id=section.id, effective_date=date(2001, 1, 1), end_date=date(2020, 7, 1),
                status="superseded", raw_format="state_xml", raw_text="[Made-up text.] The earlier wording of rule 1.",
                source_hash="fakehash-ca-example-1-v1", source_id=SEED_SOURCE_ID, effective_date_basis="source",
            )
            db.add(earlier)
            db.flush()
            db.add(
                CaseStatuteImpact(
                    statute_version_id=earlier.id, case_name="Earlier v. Example (made up)",
                    case_citation="1 Example 2 (2010)", court="Example Court", decision_date=date(2010, 1, 1),
                    impact_type="struck_down_in_part", verification_status="human_verified",
                    reviewed_by="legal-editor-sam-lee",
                )
            )


def _add_law_about_to_change(db: Session, jurisdiction: Jurisdiction) -> None:
    """Two sections with one number: today's words, and the words that replace them next month."""
    changes = date.today() + timedelta(days=30)
    day = f"{changes:%B} {changes.day}, {changes.year}"
    title = CodeNode(
        jurisdiction_id=jurisdiction.id, node_type="title", citation="Cal. Changing Code", heading="Changing Code", sort_order=3
    )
    db.add(title)
    db.flush()
    endings = {
        "Kite permits, later rule": f"This section shall become operative on {day}.",
        "Kite permits, current rule": f"This section shall remain in effect only until {day}, and as of that date is repealed.",
    }
    for i, (heading, ending) in enumerate(endings.items(), 1):
        section = CodeNode(
            jurisdiction_id=jurisdiction.id, node_type="section", parent_id=title.id, citation="Cal. Changing Code § 5",
            section_number="5", heading=heading, sort_order=i,
        )
        db.add(section)
        db.flush()
        db.add(
            StatuteVersion(
                code_node_id=section.id, effective_date=date(2020, 7, 1), status="active", raw_format="state_xml",
                raw_text=f"[Made-up text.] (a) A kite permit costs ${i}.\n\n(b) {ending}",
                source_hash=f"fakehash-ca-changing-{i}", source_id=SEED_SOURCE_ID, effective_date_basis="as_of_copy",
            )
        )


def _add_topic_law(db: Session, jurisdiction: Jurisdiction) -> None:
    """A law that a topic page lists, under the number it really has."""
    section = CodeNode(
        jurisdiction_id=jurisdiction.id, node_type="section", citation="Cal. Lab. Code § 510", section_number="510",
        heading="Overtime pay (made up)", sort_order=4,
    )
    db.add(section)
    db.flush()
    db.add(
        StatuteVersion(
            code_node_id=section.id, effective_date=date(2020, 7, 1), status="active", raw_format="state_xml",
            raw_text="[Made-up text.] Extra hours earn extra pay.", source_hash="fakehash-ca-overtime",
            source_id=SEED_SOURCE_ID, effective_date_basis="as_of_copy",
        )
    )


def _add_coverage(db: Session) -> None:
    """One line of each kind for the coverage page."""
    db.add_all([
        LawCoverage(
            jurisdiction_code="CA", jurisdiction_name="California", corpus="statutes", status="partial",
            source_id=SEED_SOURCE_ID, loaded_sections=121, expected_sections=500,
            known_gaps="379 made-up sections are missing.", as_of=date(2026, 10, 1),
        ),
        LawCoverage(jurisdiction_code="CA", jurisdiction_name="California", corpus="regulations", status="missing"),
        LawCoverage(jurisdiction_code="GU", jurisdiction_name="Guam", corpus="statutes", status="missing"),
        LawCoverage(
            jurisdiction_code="US", jurisdiction_name="United States", corpus="constitution", status="missing",
            official_url="https://constitution.congress.gov/",
        ),
        LawCoverage(jurisdiction_code="OH", jurisdiction_name="Ohio", corpus="statutes", status="missing"),
    ])


def run() -> None:
    refuse_shared_database(engine.url.host)
    db = SessionLocal()
    try:
        # Jurisdictions
        us = Jurisdiction(level="federal", name="United States", abbreviation="US")
        california = Jurisdiction(level="state", name="California", abbreviation="CA")
        texas = Jurisdiction(level="state", name="Texas", abbreviation="TX")
        db.add_all([us, california, texas])
        db.flush()

        # --- Federal: 18 U.S.C. § 1001 (false statements), active ---
        title18 = CodeNode(
            jurisdiction_id=us.id,
            node_type="title",
            citation="18 U.S.C.",
            heading="Crimes and Criminal Procedure",
            sort_order=18,
            source_url="https://uscode.house.gov/view.xhtml?path=/prelim@title18",
        )
        db.add(title18)
        db.flush()

        sec_1001 = CodeNode(
            jurisdiction_id=us.id,
            node_type="section",
            parent_id=title18.id,
            citation="18 U.S.C. § 1001",
            section_number="1001",
            heading="Statements or entries generally",
            sort_order=1001,
            source_url="https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title18-section1001",
        )
        db.add(sec_1001)
        db.flush()

        sv_1001 = StatuteVersion(
            code_node_id=sec_1001.id,
            effective_date=date(1996, 1, 1),
            end_date=None,
            status="active",
            raw_text=(
                "Whoever, in any matter within the jurisdiction of the executive, legislative, "
                "or judicial branch of the Government of the United States, knowingly and "
                "willfully falsifies, conceals, or covers up by any trick, scheme, or device a "
                "material fact, or makes any materially false, fictitious, or fraudulent "
                "statement or representation, shall be fined under this title, imprisoned not "
                "more than 5 years..."
            ),
            raw_format="uslm_xml",
            source_hash="fakehash-18usc1001-v1",
        )
        db.add(sv_1001)
        db.flush()

        db.add(
            PlainLanguageSummary(
                statute_version_id=sv_1001.id,
                summary_text=(
                    "It is a federal crime to lie to a federal official about something "
                    "important, as long as you know the lie is false. This can lead to fines "
                    "or up to 5 years in prison."
                ),
                reading_grade_level=5.8,
                model_used="claude-sonnet-5",
                human_reviewed=True,
                reviewed_by="editor-jane-doe",
            )
        )
        # An UNREVIEWED draft summary for the same statute -- must never be
        # returned by GET /statute/:id. This is the fixture the enforcement
        # test exercises.
        db.add(
            PlainLanguageSummary(
                statute_version_id=sv_1001.id,
                summary_text="Draft: lying to the feds is bad, don't do it (needs review).",
                reading_grade_level=4.1,
                model_used="claude-sonnet-5",
                human_reviewed=False,
            )
        )

        # --- Federal: 42 U.S.C. § 1983 (civil rights), active, with a
        # human-verified "narrowed" judicial treatment and an unverified
        # AI-candidate treatment that must never surface. ---
        title42 = CodeNode(
            jurisdiction_id=us.id,
            node_type="title",
            citation="42 U.S.C.",
            heading="The Public Health and Welfare",
            sort_order=42,
        )
        db.add(title42)
        db.flush()

        sec_1983 = CodeNode(
            jurisdiction_id=us.id,
            node_type="section",
            parent_id=title42.id,
            citation="42 U.S.C. § 1983",
            section_number="1983",
            heading="Civil action for deprivation of rights",
            sort_order=1983,
        )
        db.add(sec_1983)
        db.flush()

        sv_1983 = StatuteVersion(
            code_node_id=sec_1983.id,
            effective_date=date(1979, 1, 1),
            end_date=None,
            status="active",
            raw_text=(
                "Every person who, under color of any statute, ordinance, regulation, custom, "
                "or usage, of any State ... subjects, or causes to be subjected, any citizen of "
                "the United States ... to the deprivation of any rights, privileges, or "
                "immunities secured by the Constitution and laws, shall be liable to the party "
                "injured in an action at law, suit in equity, or other proper proceeding for "
                "redress..."
            ),
            raw_format="uslm_xml",
            source_hash="fakehash-42usc1983-v1",
        )
        db.add(sv_1983)
        db.flush()

        db.add(
            PlainLanguageSummary(
                statute_version_id=sv_1983.id,
                summary_text=(
                    "If a government official violates your constitutional rights while doing "
                    "their job, you can sue them in court for damages. You can sue:\n"
                    "- a police officer; or\n"
                    "- another person who used the power of the state, such as:\n"
                    "  - a jail guard; or\n"
                    "  - a school official."
                ),
                reading_grade_level=6.2,
                model_used="claude-sonnet-5",
                human_reviewed=True,
                reviewed_by="editor-jane-doe",
            )
        )

        db.add(
            CaseStatuteImpact(
                statute_version_id=sv_1983.id,
                case_name="Monell v. Dep't of Soc. Servs.",
                case_citation="436 U.S. 658 (1978)",
                court="Supreme Court of the United States",
                decision_date=date(1978, 6, 6),
                impact_type="narrowed",
                courtlistener_id="cl-fake-monell-1978",
                verification_status="human_verified",
                reviewed_by="legal-editor-sam-lee",
                reviewed_at=date(2026, 1, 15),
                notes="Confirmed: municipalities only liable for their own unconstitutional policy/custom, not respondeat superior.",
            )
        )
        # Unverified AI candidate -- must never be exposed via the API.
        db.add(
            CaseStatuteImpact(
                statute_version_id=sv_1983.id,
                case_name="Fictional v. Example (AI candidate, unverified)",
                case_citation="999 F.3d 1 (9th Cir. 2026)",
                court="U.S. Court of Appeals for the Ninth Circuit",
                decision_date=date(2026, 3, 1),
                impact_type="struck_down_in_part",
                verification_status="ai_candidate",
                notes="LLM-proposed candidate, not yet reviewed by a human legal editor.",
            )
        )

        # --- California: zombie-law example. On the books (active) AND
        # struck down by a court -- the hard rule the schema must preserve. ---
        ca_penal = CodeNode(
            jurisdiction_id=california.id,
            node_type="title",
            citation="Cal. Penal Code",
            heading="Penal Code",
            sort_order=1,
        )
        db.add(ca_penal)
        db.flush()

        ca_sec_287 = CodeNode(
            jurisdiction_id=california.id,
            node_type="section",
            parent_id=ca_penal.id,
            citation="Cal. Penal Code § 286.5 (fictionalized, illustrative)",
            section_number="286.5",
            heading="Illustrative zombie-law example statute",
            sort_order=2865,
        )
        db.add(ca_sec_287)
        db.flush()

        sv_ca = StatuteVersion(
            code_node_id=ca_sec_287.id,
            effective_date=date(1975, 1, 1),
            end_date=None,
            status="active",  # never repealed by the legislature -- still "on the books"
            raw_text=(
                "[Fictionalized, illustrative text for seed/testing purposes only.] This "
                "section remains codified in the state penal code and has not been repealed "
                "by the legislature."
            ),
            raw_format="state_xml",
            source_hash="fakehash-ca-zombie-v1",
        )
        db.add(sv_ca)
        db.flush()

        db.add(
            PlainLanguageSummary(
                statute_version_id=sv_ca.id,
                summary_text=(
                    "This old state law is still printed in the law books, but courts have "
                    "ruled it can't be enforced. Lawmakers haven't formally removed it yet."
                ),
                reading_grade_level=5.4,
                model_used="claude-sonnet-5",
                human_reviewed=True,
                reviewed_by="editor-jane-doe",
            )
        )
        db.add(
            CaseStatuteImpact(
                statute_version_id=sv_ca.id,
                case_name="Illustrative Court Ruling (fictionalized for seed data)",
                case_citation="123 Cal. App. 5th 456 (2003)",
                court="California Court of Appeal",
                decision_date=date(2003, 9, 1),
                impact_type="struck_down_whole",
                explanation="The state cannot enforce this law. It is still printed in the code.",
                courtlistener_id="cl-fake-ca-zombie-2003",
                verification_status="human_verified",
                reviewed_by="legal-editor-sam-lee",
                reviewed_at=date(2026, 2, 1),
                notes="Illustrative fixture demonstrating 'on the books' + 'struck down' coexisting.",
            )
        )

        db.add(
            DemographicImpactAnnotation(
                code_node_id=sec_1001.id,
                dimension="race",
                finding_text=(
                    "Example curated finding (fixture data): according to [Fictional Source], "
                    "enforcement of comparable federal false-statement charges showed "
                    "disparities by race in charging rates in the studied sample."
                ),
                source_name="Fictional Source for Seed Data",
                source_url="https://example.org/fictional-source",
                source_year=2023,
                population_studied="Illustrative sample only -- not real research.",
                added_by="editorial-staff-seed",
            )
        )

        # --- Texas: repealed statute, no live summary. ---
        tx_title = CodeNode(
            jurisdiction_id=texas.id,
            node_type="title",
            citation="Tex. Penal Code",
            heading="Penal Code",
            sort_order=1,
        )
        db.add(tx_title)
        db.flush()

        tx_sec = CodeNode(
            jurisdiction_id=texas.id,
            node_type="section",
            parent_id=tx_title.id,
            citation="Tex. Penal Code § 21.06 (fictionalized, illustrative)",
            section_number="21.06",
            heading="Illustrative repealed statute example",
            sort_order=2106,
        )
        db.add(tx_sec)
        db.flush()

        sv_tx = StatuteVersion(
            code_node_id=tx_sec.id,
            effective_date=date(1974, 1, 1),
            end_date=date(2023, 1, 1),
            status="repealed",
            raw_text="[Fictionalized, illustrative text.] This section was formally repealed by the state legislature.",
            raw_format="state_xml",
            source_hash="fakehash-tx-repealed-v1",
        )
        db.add(sv_tx)
        db.flush()

        # Citation graph: 18 U.S.C. 1001 references 42 U.S.C. 1983 (fictional, illustrative)
        db.add(
            CitationEdge(
                from_node_id=sec_1001.id,
                to_node_id=sec_1983.id,
                edge_type="references",
            )
        )

        _add_browsing_cases(db, california)
        _add_law_about_to_change(db, california)
        _add_topic_law(db, california)
        _add_coverage(db)

        db.commit()
        print("Seed complete.")
        print(f"  jurisdictions: {db.query(Jurisdiction).count()}")
        print(f"  code_nodes: {db.query(CodeNode).count()}")
        print(f"  statute_versions: {db.query(StatuteVersion).count()}")
        print(f"  plain_language_summaries: {db.query(PlainLanguageSummary).count()}")
        print(f"  case_statute_impacts: {db.query(CaseStatuteImpact).count()}")
        print(f"  demographic_impact_annotations: {db.query(DemographicImpactAnnotation).count()}")
        print(f"  citation_edges: {db.query(CitationEdge).count()}")
    finally:
        db.close()


if __name__ == "__main__":
    run()
