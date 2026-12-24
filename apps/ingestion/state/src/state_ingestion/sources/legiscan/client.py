"""LegiScan API client — legislative *process* data (bills, sessions, people,
roll calls) across all 50 states + DC + Puerto Rico.

Per docs/mvp-tech-spec.md §2 and the research report, LegiScan is explicitly
**not** a substitute for codified statute text. It has no endpoint that
returns "the current text of a state's code" — only bill text (as introduced,
amended, enrolled, enacted) and session/status metadata. This client exists
for two narrow uses:

1. Change detection: watch a state's `session` / `masterlist` for bills whose
   status reaches "Act"/"Chaptered" and that amend a code section we have
   already ingested, as a signal to re-run that state's statute adapter.
2. Legislative context surfaced alongside a statute (e.g. "this section was
   last amended by 2026 S.B. 123").

It must never be queried as if it carried authoritative statute text, and no
adapter should use `getBillText` output as `IRStatuteVersion.raw_text`.

API docs: https://legiscan.com/gaits/documentation/legiscan
"""

from __future__ import annotations

from typing import Any

import httpx

from state_ingestion.config import settings

BASE_URL = "https://api.legiscan.com/"


class LegiScanError(RuntimeError):
    pass


class LegiScanClient:
    def __init__(self, api_key: str | None = None, *, timeout: float = 30.0) -> None:
        self.api_key = api_key or settings.legiscan_api_key
        if not self.api_key:
            raise LegiScanError(
                "No LegiScan API key configured. Set LEGISCAN_API_KEY in the repo's .env."
            )
        self._client = httpx.Client(base_url=BASE_URL, timeout=timeout)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "LegiScanClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _call(self, op: str, **params: Any) -> dict[str, Any]:
        query = {"key": self.api_key, "op": op, **params}
        resp = self._client.get("/", params=query)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("status") != "OK":
            raise LegiScanError(f"LegiScan op={op} returned status={payload.get('status')!r}: {payload}")
        return payload

    def get_session_list(self, state: str) -> list[dict[str, Any]]:
        """All legislative sessions LegiScan has for a state (two-letter abbr)."""
        payload = self._call("getSessionList", state=state.upper())
        return payload.get("sessions", [])

    def get_master_list(self, *, state: str | None = None, session_id: int | None = None) -> dict[str, Any]:
        """Current bill list (id, number, status, last action, change_hash) for a
        state's active session, or a specific session_id. The `change_hash` per
        bill is LegiScan's own change-detection token — compare against a stored
        value to know whether to re-fetch a bill's detail."""
        if session_id is not None:
            payload = self._call("getMasterList", id=session_id)
        elif state is not None:
            payload = self._call("getMasterList", state=state.upper())
        else:
            raise ValueError("must pass either state or session_id")
        return payload.get("masterlist", {})

    def get_bill(self, bill_id: int) -> dict[str, Any]:
        """Full bill detail: sponsors, status history, subjects, and (crucially)
        references to the statute sections it amends, where LegiScan has parsed
        them out. Use this to find candidate re-ingestion triggers, not as a
        statute-text source."""
        payload = self._call("getBill", id=bill_id)
        return payload.get("bill", {})

    def search(self, state: str, query: str, *, year: int | None = None) -> list[dict[str, Any]]:
        """Full-text search over bill text/titles for a state. Useful for
        locating the bill(s) that most recently amended a given code section,
        e.g. search(state="NY", query='"Penal Law" "1.05"')."""
        params: dict[str, Any] = {"state": state.upper(), "query": query}
        if year is not None:
            params["year"] = year
        payload = self._call("getSearch", **params)
        results = payload.get("searchresult", {})
        return [v for k, v in results.items() if k.isdigit()]

    def enacted_bills_since(self, state: str) -> list[dict[str, Any]]:
        """Convenience wrapper: bills in the state's current master list whose
        status indicates they were signed into law (LegiScan status code 4 =
        "Passed"/Act in LegiScan's status enum covers Enacted/Chaptered in
        most states' pipelines — treat this as a change-detection candidate
        list, not a guarantee the statute text has actually changed yet)."""
        master = self.get_master_list(state=state)
        enacted = []
        for key, bill in master.items():
            if key == "session" or not isinstance(bill, dict):
                continue
            if bill.get("status") == 4:
                enacted.append(bill)
        return enacted
