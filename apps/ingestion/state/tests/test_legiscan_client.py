import httpx
import pytest
import respx

from state_ingestion.sources.legiscan.client import LegiScanClient, LegiScanError


def test_client_requires_api_key(monkeypatch):
    from state_ingestion import config as config_module

    monkeypatch.setattr(config_module.settings, "legiscan_api_key", "", raising=False)
    with pytest.raises(LegiScanError):
        LegiScanClient(api_key=None)


@respx.mock
def test_get_session_list():
    respx.get("https://api.legiscan.com/", params={"key": "test-key", "op": "getSessionList", "state": "NY"}).mock(
        return_value=httpx.Response(
            200, json={"status": "OK", "sessions": [{"session_id": 1, "year_start": 2025}]}
        )
    )
    client = LegiScanClient(api_key="test-key")
    sessions = client.get_session_list("ny")
    assert sessions == [{"session_id": 1, "year_start": 2025}]


@respx.mock
def test_get_master_list_by_state():
    respx.get(
        "https://api.legiscan.com/", params={"key": "test-key", "op": "getMasterList", "state": "NY"}
    ).mock(
        return_value=httpx.Response(
            200,
            json={
                "status": "OK",
                "masterlist": {
                    "session": {"session_id": 1},
                    "1": {"bill_id": 1, "status": 4},
                    "2": {"bill_id": 2, "status": 1},
                },
            },
        )
    )
    client = LegiScanClient(api_key="test-key")
    master = client.get_master_list(state="ny")
    assert master["1"]["status"] == 4


def test_get_master_list_requires_state_or_session_id():
    client = LegiScanClient(api_key="test-key")
    with pytest.raises(ValueError):
        client.get_master_list()


@respx.mock
def test_get_bill():
    respx.get("https://api.legiscan.com/", params={"key": "test-key", "op": "getBill", "id": "123"}).mock(
        return_value=httpx.Response(200, json={"status": "OK", "bill": {"bill_id": 123, "title": "An Act"}})
    )
    client = LegiScanClient(api_key="test-key")
    bill = client.get_bill(123)
    assert bill["bill_id"] == 123


@respx.mock
def test_search_returns_only_numbered_result_entries():
    respx.get(
        "https://api.legiscan.com/",
        params={"key": "test-key", "op": "getSearch", "state": "NY", "query": "Penal Law"},
    ).mock(
        return_value=httpx.Response(
            200,
            json={
                "status": "OK",
                "searchresult": {
                    "summary": {"page": 1},  # non-numeric key, must be excluded
                    "0": {"bill_id": 1, "relevance": 90},
                    "1": {"bill_id": 2, "relevance": 80},
                },
            },
        )
    )
    client = LegiScanClient(api_key="test-key")
    results = client.search("ny", "Penal Law")
    assert len(results) == 2
    assert all("bill_id" in r for r in results)


@respx.mock
def test_enacted_bills_since_filters_by_status_code_4():
    respx.get(
        "https://api.legiscan.com/", params={"key": "test-key", "op": "getMasterList", "state": "NY"}
    ).mock(
        return_value=httpx.Response(
            200,
            json={
                "status": "OK",
                "masterlist": {
                    "session": {"session_id": 1},
                    "1": {"bill_id": 1, "status": 4},
                    "2": {"bill_id": 2, "status": 1},
                },
            },
        )
    )
    client = LegiScanClient(api_key="test-key")
    enacted = client.enacted_bills_since("ny")
    assert len(enacted) == 1
    assert enacted[0]["bill_id"] == 1


@respx.mock
def test_call_raises_on_non_ok_status():
    respx.get(
        "https://api.legiscan.com/", params={"key": "test-key", "op": "getSessionList", "state": "ZZ"}
    ).mock(return_value=httpx.Response(200, json={"status": "ERROR", "alert": {"message": "bad state"}}))
    client = LegiScanClient(api_key="test-key")
    with pytest.raises(LegiScanError):
        client.get_session_list("zz")
