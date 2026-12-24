from datetime import date

from state_ingestion.common.adapter_base import StructuredSourceAdapter
from state_ingestion.common.ir import IRDocument


class _DummyAdapter(StructuredSourceAdapter):
    state_abbr = "ZZ"
    state_name = "Dummyland"

    def fetch(self, as_of: date | None = None) -> IRDocument:
        return IRDocument(jurisdiction=self.jurisdiction())


def test_jurisdiction_builds_from_state_abbr_and_name():
    adapter = _DummyAdapter()
    jurisdiction = adapter.jurisdiction()
    assert jurisdiction.name == "Dummyland"
    assert jurisdiction.abbreviation == "ZZ"
    assert jurisdiction.level == "state"


def test_fetch_uses_jurisdiction_helper_not_a_duplicated_construction():
    doc = _DummyAdapter().fetch()
    assert doc.jurisdiction.abbreviation == "ZZ"
    assert doc.jurisdiction.name == "Dummyland"
