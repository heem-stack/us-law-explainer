import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.models import CaseStatuteImpact, CodeNode, DemographicImpactAnnotation, Jurisdiction, StatuteVersion
from tests.factories import make_code_node, make_jurisdiction, make_statute_version


def test_jurisdiction_level_check_constraint_rejects_invalid_value(db_session):
    db_session.add(Jurisdiction(level="county", name="Nowhere County"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_jurisdiction_level_check_constraint_accepts_valid_values(db_session):
    make_jurisdiction(db_session, level="federal", name="United States")
    make_jurisdiction(db_session, level="state", name="California")
    # no exception means both valid values pass the CHECK constraint


def test_statute_version_status_check_constraint_rejects_invalid_value(db_session):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction)
    db_session.add(
        StatuteVersion(
            code_node_id=node.id,
            effective_date="2020-01-01",
            status="struck_down",  # not a valid statute_version.status value
            raw_text="x",
            raw_format="uslm_xml",
            source_hash="h",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


@pytest.mark.parametrize("status", ["active", "amended", "repealed", "superseded"])
def test_statute_version_status_check_constraint_accepts_valid_values(db_session, status):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction)
    make_statute_version(db_session, node, status=status)


def test_case_statute_impact_type_check_constraint_rejects_invalid_value(db_session):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction)
    version = make_statute_version(db_session, node)
    db_session.add(
        CaseStatuteImpact(
            statute_version_id=version.id,
            case_name="Test",
            case_citation="1 U.S. 1",
            court="Test Court",
            decision_date="2020-01-01",
            impact_type="made_illegal",  # invalid
            verification_status="ai_candidate",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_case_statute_impact_verification_status_check_constraint_rejects_invalid_value(db_session):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction)
    version = make_statute_version(db_session, node)
    db_session.add(
        CaseStatuteImpact(
            statute_version_id=version.id,
            case_name="Test",
            case_citation="1 U.S. 1",
            court="Test Court",
            decision_date="2020-01-01",
            impact_type="struck_down_whole",
            verification_status="maybe",  # invalid
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_case_statute_impact_defaults_to_ai_candidate(db_session):
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction)
    version = make_statute_version(db_session, node)
    impact = CaseStatuteImpact(
        statute_version_id=version.id,
        case_name="Test",
        case_citation="1 U.S. 1",
        court="Test Court",
        decision_date="2020-01-01",
        impact_type="struck_down_whole",
    )
    db_session.add(impact)
    db_session.flush()
    db_session.refresh(impact)
    assert impact.verification_status == "ai_candidate"


def test_demographic_impact_annotation_dimension_check_constraint_rejects_invalid_value(db_session):
    db_session.add(
        DemographicImpactAnnotation(
            dimension="political_party",  # not in the allowed enum
            finding_text="x",
            source_name="x",
            source_url="https://example.org",
            source_year=2023,
            added_by="editorial-staff",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_demographic_impact_annotation_requires_population_studied(db_session):
    """Spec §6.3: 'Every record requires source_name, source_url,
    source_year, and population_studied.' Caught missing (nullable in the
    DB, contradicted by a service-layer comment claiming it was already
    enforced) in a design-review pass."""
    db_session.add(
        DemographicImpactAnnotation(
            dimension="race",
            finding_text="x",
            source_name="x",
            source_url="https://example.org",
            source_year=2023,
            added_by="editorial-staff",
            # population_studied omitted
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_statute_version_requires_valid_code_node_foreign_key(db_session):
    import uuid

    db_session.add(
        StatuteVersion(
            code_node_id=uuid.uuid4(),  # does not exist
            effective_date="2020-01-01",
            status="active",
            raw_text="x",
            raw_format="uslm_xml",
            source_hash="h",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def _search_row(db_session, node):
    return db_session.execute(
        text("SELECT statute_version_id, tsv::text FROM law_search WHERE code_node_id = :id"), {"id": node.id}
    ).one_or_none()


def test_search_index_follows_the_current_version(db_session):
    """law_search is kept by triggers, so any writer that closes a version or
    renames a section keeps search right without knowing the table exists."""
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction)
    old = make_statute_version(db_session, node, raw_text="unreasonable searches and seizures")
    assert "seizur" in _search_row(db_session, node).tsv

    old.end_date = "2025-01-01"
    db_session.flush()
    assert _search_row(db_session, node) is None

    new = make_statute_version(db_session, node, raw_text="quartering of soldiers")
    row = _search_row(db_session, node)
    assert row.statute_version_id == new.id and "soldier" in row.tsv and "seizur" not in row.tsv

    node.heading = "Lodging of militia"
    db_session.flush()
    assert "militia" in _search_row(db_session, node).tsv


def test_statute_can_be_simultaneously_active_and_struck_down(db_session):
    """The hard rule from tech spec §4: statute_version.status and
    case_statute_impact are separate fields, so a statute can be both 'on
    the books' (active) and 'struck down by a court' at the same time --
    this must never collapse into a single status field."""
    jurisdiction = make_jurisdiction(db_session)
    node = make_code_node(db_session, jurisdiction)
    version = make_statute_version(db_session, node, status="active")

    db_session.add(
        CaseStatuteImpact(
            statute_version_id=version.id,
            case_name="Zombie Law Test Case",
            case_citation="1 U.S. 1 (1999)",
            court="Test Court",
            decision_date="1999-01-01",
            impact_type="struck_down_whole",
            verification_status="human_verified",
        )
    )
    db_session.flush()
    db_session.refresh(version)

    assert version.status == "active"
    assert len(version.impacts) == 1
    assert version.impacts[0].impact_type == "struck_down_whole"
    assert version.impacts[0].verification_status == "human_verified"
