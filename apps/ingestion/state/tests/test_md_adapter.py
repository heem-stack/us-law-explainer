from datetime import date

import httpx
import pytest
import respx

from state_ingestion.sources.md.adapter import MarylandAdapter
from state_ingestion.sources.md.scraper import parse_statute_page

# This is the real page chrome + embedded statute fragment confirmed via a
# direct curl of
# mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gag&section=1-101&enactments=false
# during the format audit, trimmed of unrelated page chrome but keeping the
# div#StatuteText content verbatim (including the site's own embedded,
# non-standard nested <html> tag).
REAL_PAGE_FRAGMENT = """<!DOCTYPE html>
<html>
<body>
<div class="container">
<div id="StatuteText">
<html><div style="text-align: center;"><span style="font-weight: bold;">Article - Agriculture</span></div><br><br><div class="row"><div class="btn-group" role="group"><button class="btn sub-navbar-button Next">Next</button></div></div><br><br>&sect;1&ndash;101.<br><br>&nbsp;&nbsp;&nbsp;&nbsp;(a)&nbsp;&nbsp;&nbsp;&nbsp;In this article the following words have the meanings indicated.<br><br>&nbsp;&nbsp;&nbsp;&nbsp;(b)&nbsp;&nbsp;&nbsp;&nbsp;&ldquo;Any state&rdquo; means any state, possession or territory of the United States, the District of Columbia, or the Commonwealth of Puerto Rico.<br><br><div class="row"><div class="btn-group" role="group"><button class="btn sub-navbar-button Next">Next</button></div></div><br></html>
</div>
</div>
</body>
</html>
"""


def test_parse_statute_page_extracts_article_section_and_body():
    section = parse_statute_page(REAL_PAGE_FRAGMENT, article_code="gag")

    assert section.article_code == "gag"
    assert section.article_name == "Agriculture"
    assert section.section_number == "1-101"
    assert "In this article the following words have the meanings indicated." in section.text
    assert "Any state" in section.text
    # Page chrome must not leak into the parsed body.
    assert "Next" not in section.text


@respx.mock
def test_maryland_adapter_builds_ir_document_with_source_hash():
    respx.get(
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText",
        params={"article": "gag", "section": "1-101", "enactments": "false"},
    ).mock(return_value=httpx.Response(200, text=REAL_PAGE_FRAGMENT))

    adapter = MarylandAdapter(sections=[("gag", "1-101")])
    doc = adapter.fetch()

    assert doc.jurisdiction.abbreviation == "MD"
    assert len(doc.nodes) == 1
    assert doc.nodes[0].citation == "Md. Code, Agriculture § 1-101"
    assert len(doc.statute_versions) == 1
    assert doc.statute_versions[0].raw_format == "html_scrape"
    assert doc.statute_versions[0].source_hash  # non-empty sha256 hex digest


def test_maryland_adapter_rejects_as_of():
    adapter = MarylandAdapter(sections=[])
    with pytest.raises(NotImplementedError):
        adapter.fetch(as_of=date(2020, 1, 1))
