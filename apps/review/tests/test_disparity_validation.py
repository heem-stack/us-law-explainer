import pytest
from pydantic import ValidationError

from app.schemas import DemographicAnnotationCreate

VALID = dict(
    dimension="race",
    finding_text="Some finding.",
    source_name="U.S. Sentencing Commission",
    source_url="https://www.ussc.gov/research/research-reports/2023-demographic-differences-federal-sentencing",
    source_year=2023,
    population_studied="Federal offenders, comparable-case subset.",
    added_by="jane.editor",
)


def test_valid_entry_passes():
    DemographicAnnotationCreate(**VALID)


@pytest.mark.parametrize(
    "missing_field", ["source_name", "source_url", "source_year", "population_studied", "added_by"]
)
def test_required_fields_are_enforced(missing_field):
    data = {k: v for k, v in VALID.items() if k != missing_field}
    with pytest.raises(ValidationError):
        DemographicAnnotationCreate(**data)


def test_empty_string_required_field_rejected():
    data = dict(VALID, population_studied="")
    with pytest.raises(ValidationError):
        DemographicAnnotationCreate(**data)


def test_source_url_must_be_http():
    data = dict(VALID, source_url="www.ussc.gov/not-a-url")
    with pytest.raises(ValidationError):
        DemographicAnnotationCreate(**data)


def test_invalid_dimension_rejected():
    data = dict(VALID, dimension="religion")
    with pytest.raises(ValidationError):
        DemographicAnnotationCreate(**data)


def test_source_year_out_of_range_rejected():
    data = dict(VALID, source_year=1500)
    with pytest.raises(ValidationError):
        DemographicAnnotationCreate(**data)
