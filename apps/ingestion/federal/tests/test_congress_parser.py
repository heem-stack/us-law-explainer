"""Tests against a hand-built mock fixture shaped like the documented
Congress.gov bill-detail response (no live API key was available this
pass — see sources/congress/client.py and
tests/fixtures/congress_bill_mock.json for details)."""

import json
from datetime import date
from pathlib import Path

from federal_ingestion.sources.congress.parser import parse_bill

FIXTURE = Path(__file__).parent / "fixtures" / "congress_bill_mock.json"


def _parse():
    payload = json.loads(FIXTURE.read_text())
    return parse_bill(payload)


def test_parses_bill_identity():
    bill = _parse()
    assert bill.congress == 118
    assert bill.bill_type == "HR"
    assert bill.bill_number == "1234"
    assert bill.title == "Example Act of 2023"


def test_parses_latest_action():
    bill = _parse()
    assert bill.latest_action_date == date(2023, 3, 1)
    assert "Committee on the Judiciary" in bill.latest_action_text


def test_parses_sponsor_names():
    bill = _parse()
    assert bill.sponsor_names == ["Rep. Placeholder, Jordan"]


def test_missing_latest_action_is_handled():
    bill = parse_bill({"bill": {"congress": 1, "number": "1", "type": "S", "title": "Untitled"}})
    assert bill.latest_action_date is None
    assert bill.latest_action_text is None
    assert bill.sponsor_names == []
