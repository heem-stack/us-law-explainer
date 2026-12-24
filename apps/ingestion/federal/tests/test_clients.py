"""Tests for the client-layer (HTTP-fetching) code in each source module.

These were previously untested entirely -- only the parsers (fed from
hand-captured real samples) had coverage. Here we use `httpx.MockTransport`
to exercise request construction, response handling, and error paths
without live network access, by monkeypatching each module's module-level
`httpx` to a client built on the mock transport.
"""

from __future__ import annotations

import io
import zipfile

import httpx
import pytest

from federal_ingestion.sources.congress import client as congress_client
from federal_ingestion.sources.ecfr import client as ecfr_client
from federal_ingestion.sources.govinfo import client as govinfo_client
from federal_ingestion.sources.uslm import client as uslm_client


def _patch_httpx_get(monkeypatch, module, handler):
    """Routes `module.httpx.get(...)` through an `httpx.MockTransport`."""
    mock_client = httpx.Client(transport=httpx.MockTransport(handler))

    def fake_get(url, *, params=None, headers=None, timeout=None, follow_redirects=False):
        return mock_client.get(url, params=params, headers=headers)

    monkeypatch.setattr(module.httpx, "get", fake_get)


# --- uslm/client.py ---------------------------------------------------------


def test_title_zip_url_format():
    release_point = uslm_client.ReleasePoint(congress=119, public_law_suffix="162not155")
    url = uslm_client.title_zip_url(1, release_point)
    assert url == (
        "https://uscode.house.gov/download/releasepoints/us/pl/119/162not155/"
        "xml_usc01@119-162not155.zip"
    )


def test_title_zip_url_zero_pads_title_number():
    release_point = uslm_client.ReleasePoint(congress=119, public_law_suffix="162not155")
    url = uslm_client.title_zip_url(5, release_point)
    assert "xml_usc05@" in url


def _make_zip(name: str, content: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(name, content)
    return buf.getvalue()


def test_extract_single_xml_member():
    zip_bytes = _make_zip("usc01.xml", b"<uscDoc>hello</uscDoc>")
    assert uslm_client._extract_single_xml_member(zip_bytes) == b"<uscDoc>hello</uscDoc>"


def test_extract_single_xml_member_raises_without_xml():
    zip_bytes = _make_zip("readme.txt", b"not xml")
    with pytest.raises(ValueError, match="xml"):
        uslm_client._extract_single_xml_member(zip_bytes)


def test_fetch_title_xml_downloads_and_unzips(monkeypatch):
    zip_bytes = _make_zip("usc01.xml", b"<uscDoc>fetched</uscDoc>")

    def handler(request: httpx.Request) -> httpx.Response:
        assert "xml_usc01@119-162not155.zip" in str(request.url)
        return httpx.Response(200, content=zip_bytes)

    _patch_httpx_get(monkeypatch, uslm_client, handler)
    release_point = uslm_client.ReleasePoint(congress=119, public_law_suffix="162not155")
    result = uslm_client.fetch_title_xml(1, release_point)
    assert result == b"<uscDoc>fetched</uscDoc>"


def test_fetch_title_xml_raises_on_http_error(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    _patch_httpx_get(monkeypatch, uslm_client, handler)
    release_point = uslm_client.ReleasePoint(congress=119, public_law_suffix="162not155")
    with pytest.raises(httpx.HTTPStatusError):
        uslm_client.fetch_title_xml(1, release_point)


# --- ecfr/client.py ----------------------------------------------------------


def test_fetch_titles(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).endswith("/titles.json")
        return httpx.Response(200, json={"titles": [{"number": 1, "name": "General Provisions"}]})

    _patch_httpx_get(monkeypatch, ecfr_client, handler)
    titles = ecfr_client.fetch_titles()
    assert titles == [{"number": 1, "name": "General Provisions"}]


def test_fetch_structure(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert "/structure/2026-12-22/title-1.json" in str(request.url)
        return httpx.Response(200, json={"identifier": "1", "type": "title"})

    _patch_httpx_get(monkeypatch, ecfr_client, handler)
    structure = ecfr_client.fetch_structure(1, "2026-12-22")
    assert structure == {"identifier": "1", "type": "title"}


def test_fetch_part_xml_passes_part_as_query_param(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["part"] == "1"
        assert "/full/2026-12-22/title-1.xml" in str(request.url)
        return httpx.Response(200, content=b"<DIV5>hi</DIV5>")

    _patch_httpx_get(monkeypatch, ecfr_client, handler)
    result = ecfr_client.fetch_part_xml(1, "1", "2026-12-22")
    assert result == b"<DIV5>hi</DIV5>"


# --- govinfo/client.py -------------------------------------------------------


def test_federal_register_day_url():
    assert govinfo_client.federal_register_day_url(2026, 1, 2) == (
        "https://www.govinfo.gov/bulkdata/FR/2026/01/FR-2026-01-02.xml"
    )


def test_statutes_at_large_volume_url():
    assert govinfo_client.statutes_at_large_volume_url(138) == (
        "https://www.govinfo.gov/bulkdata/STATUTE/138/STATUTE-138.xml"
    )


def test_fetch_bulk_listing(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["accept"] == "application/json"
        assert "/json/FR/2026/01" in str(request.url)
        return httpx.Response(200, json={"files": [{"name": "FR-2026-01-02.xml"}]})

    _patch_httpx_get(monkeypatch, govinfo_client, handler)
    files = govinfo_client.fetch_bulk_listing("FR/2026/01")
    assert files == [{"name": "FR-2026-01-02.xml"}]


def test_fetch_bulk_file(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"<FEDREG>data</FEDREG>")

    _patch_httpx_get(monkeypatch, govinfo_client, handler)
    result = govinfo_client.fetch_bulk_file("https://www.govinfo.gov/bulkdata/FR/2026/01/x.xml")
    assert result == b"<FEDREG>data</FEDREG>"


def test_fetch_package_summary_raises_without_api_key(monkeypatch):
    monkeypatch.delenv("GOVINFO_API_KEY", raising=False)
    with pytest.raises(govinfo_client.MissingAPIKeyError, match="GOVINFO_API_KEY"):
        govinfo_client.fetch_package_summary("FR-2026-01-02")


def test_fetch_package_summary_sends_api_key(monkeypatch):
    monkeypatch.setenv("GOVINFO_API_KEY", "test-key-123")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["api_key"] == "test-key-123"
        return httpx.Response(200, json={"title": "a package"})

    _patch_httpx_get(monkeypatch, govinfo_client, handler)
    result = govinfo_client.fetch_package_summary("FR-2026-01-02")
    assert result == {"title": "a package"}


# --- congress/client.py -------------------------------------------------------


def test_fetch_bill_raises_without_api_key(monkeypatch):
    monkeypatch.delenv("CONGRESS_GOV_API_KEY", raising=False)
    with pytest.raises(congress_client.MissingAPIKeyError, match="CONGRESS_GOV_API_KEY"):
        congress_client.fetch_bill(118, "hr", 1234)


def test_fetch_bill_sends_api_key(monkeypatch):
    monkeypatch.setenv("CONGRESS_GOV_API_KEY", "test-key-456")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["api_key"] == "test-key-456"
        assert "/bill/118/hr/1234" in str(request.url)
        return httpx.Response(200, json={"bill": {"congress": 118}})

    _patch_httpx_get(monkeypatch, congress_client, handler)
    result = congress_client.fetch_bill(118, "hr", 1234)
    assert result == {"bill": {"congress": 118}}
