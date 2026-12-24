from datetime import date

from sqlalchemy.orm import Session

from app.models import CaseStatuteImpact, CodeNode, Jurisdiction, PlainLanguageSummary, StatuteVersion


def make_jurisdiction(db: Session, **kwargs) -> Jurisdiction:
    defaults = dict(level="federal", name="United States", abbreviation="US")
    defaults.update(kwargs)
    j = Jurisdiction(**defaults)
    db.add(j)
    db.flush()
    return j


def make_code_node(db: Session, jurisdiction: Jurisdiction, **kwargs) -> CodeNode:
    defaults = dict(
        jurisdiction_id=jurisdiction.id,
        node_type="section",
        citation="Test Code § 1",
        heading="Test heading",
        sort_order=1,
    )
    defaults.update(kwargs)
    n = CodeNode(**defaults)
    db.add(n)
    db.flush()
    return n


def make_statute_version(db: Session, code_node: CodeNode, **kwargs) -> StatuteVersion:
    defaults = dict(
        code_node_id=code_node.id,
        effective_date=date(2020, 1, 1),
        end_date=None,
        status="active",
        raw_text="Test statute text for fixtures.",
        raw_format="uslm_xml",
        source_hash="test-hash",
    )
    defaults.update(kwargs)
    v = StatuteVersion(**defaults)
    db.add(v)
    db.flush()
    return v


def make_summary(db: Session, statute_version: StatuteVersion, **kwargs) -> PlainLanguageSummary:
    defaults = dict(
        statute_version_id=statute_version.id,
        summary_text="Test plain-language summary.",
        model_used="test-model",
        human_reviewed=False,
    )
    defaults.update(kwargs)
    s = PlainLanguageSummary(**defaults)
    db.add(s)
    db.flush()
    return s


def make_impact(db: Session, statute_version: StatuteVersion, **kwargs) -> CaseStatuteImpact:
    defaults = dict(
        statute_version_id=statute_version.id,
        case_name="Test v. Case",
        case_citation="1 U.S. 1 (2020)",
        court="Test Court",
        decision_date=date(2020, 1, 1),
        impact_type="struck_down_whole",
        verification_status="ai_candidate",
    )
    defaults.update(kwargs)
    i = CaseStatuteImpact(**defaults)
    db.add(i)
    db.flush()
    return i
