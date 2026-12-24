"""Shapes a Congress.gov bill-detail JSON response into lightweight context,
not into code_node/statute_version — bill status is legislative process
data, not codified statute text (docs/mvp-tech-spec.md §2)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class BillContext(BaseModel):
    congress: int
    bill_type: str
    bill_number: str
    title: str
    latest_action_date: date | None
    latest_action_text: str | None
    sponsor_names: list[str]


def parse_bill(payload: dict) -> BillContext:
    bill = payload["bill"]
    latest_action = bill.get("latestAction") or {}
    sponsors = bill.get("sponsors") or []
    return BillContext(
        congress=bill["congress"],
        bill_type=bill["type"],
        bill_number=str(bill["number"]),
        title=bill["title"],
        latest_action_date=date.fromisoformat(latest_action["actionDate"]) if latest_action.get("actionDate") else None,
        latest_action_text=latest_action.get("text"),
        sponsor_names=[s["fullName"] for s in sponsors if "fullName" in s],
    )
