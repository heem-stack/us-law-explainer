"""Federal parsers, on small pages shaped like the official ones."""

import json
from datetime import date
from pathlib import Path
from zipfile import ZipFile

import httpx
import pytest

from law_engine import fetch as fetching
from law_engine.sources import ecfr, us_constitution, uscode

DOWNLOAD = """<p>The United States Code is current through Public Law 119-162 (12/01/2026)</p>
Current through Public Law 119-162 (December 1, 2026), except 119-155.
<a href="releasepoints/us/pl/119/162not155/xml_uscAll@119-162not155.zip">XML</a>"""

USC = """<uscDoc xmlns="http://xml.house.gov/schemas/uslm/1.0"><main>
<title identifier="/us/usc/t18"><num value="18">Title 18—</num><heading>CRIMES</heading>
<chapter identifier="/us/usc/t18/ch47"><num value="47">CHAPTER 47—</num><heading>FRAUD</heading>
<section identifier="/us/usc/t18/s1001"><num value="1001">§ 1001.</num><heading> Statements or entries generally</heading>
 <subsection><num value="a">(a)</num><chapeau> Except as otherwise provided, whoever—</chapeau>
  <paragraph><num value="1">(1)</num><content> falsifies a fact;</content></paragraph></subsection>
 <sourceCredit>(June 25, 1948.)</sourceCredit><notes><note><p>Editorial note.</p>
  <quotedContent><section><num value="9">9</num><content>Quoted act.</content></section></quotedContent></note></notes></section>
<section status="repealed" identifier="/us/usc/t18/s1002"><num value="1002">§ 1002.</num><heading>Repealed</heading></section>
</chapter></title></main></uscDoc>"""

CFR = """<ECFR><DIV1 N="29" TYPE="TITLE"><HEAD>Title 29—Labor</HEAD>
<DIV5 N="1910" TYPE="PART"><HEAD>PART 1910—SAFETY STANDARDS</HEAD><AUTH><P>29 U.S.C. 653</P></AUTH>
<DIV7 N="60" TYPE="SUBJGRP"><HEAD>General</HEAD>
<DIV8 N="1910.134" TYPE="SECTION"><HEAD>§ 1910.134   Respiratory protection.</HEAD><P>(a) Wear a <I>respirator</I>.</P>
<TABLE><TR><TD>Class</TD><TD>10</TD></TR></TABLE><CITA>[63 FR 1152]</CITA></DIV8>
<DIV8 N="1910.135" TYPE="SECTION"><HEAD>§ 1910.135   [Reserved]</HEAD></DIV8></DIV7>
<DIV9 N="Appendix A to Part 1910" TYPE="APPENDIX"><HEAD>Appendix A to Part 1910—Fit Testing</HEAD><P>Test.</P></DIV9>
</DIV5></DIV1></ECFR>"""


@pytest.fixture()
def site(monkeypatch):
    """Serves pages by the end of their address instead of the network."""
    pages: dict[str, bytes | str] = {}

    def fake(url, dest: Path, **_):
        body = next(v for k, v in pages.items() if url.endswith(k))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body if isinstance(body, bytes) else body.encode())
        return dest

    for module in (ecfr, us_constitution, uscode):
        monkeypatch.setattr(module, "fetch", fake)
    return pages


def test_us_code_section_is_whole_and_notes_stay_out(site, tmp_path):
    with ZipFile(tmp_path / "z.zip", "w") as z:
        z.writestr("usc18.xml", USC)
    site.update({"download.html": DOWNLOAD, ".zip": (tmp_path / "z.zip").read_bytes()})
    source = uscode.USCode(tmp_path / "usc")
    (law,) = source.records()
    assert (law.citation, law.heading) == ("18 U.S.C. § 1001", "Statements or entries generally")
    assert law.text == "(a) Except as otherwise provided, whoever—\n(1) falsifies a fact;"
    assert [level.name for level in law.path] == ["CRIMES", "FRAUD"]
    assert law.source_url == "https://uscode.house.gov/us/usc/t18/s1001"
    assert source.skipped == {"repealed": 1} and source.release.expected_sections == 1
    assert source.release.source.retrieved_on == date(2026, 12, 1)


def test_a_changed_us_code_page_stops_the_load():
    with pytest.raises(ValueError):
        uscode.current_release("<p>Welcome to our new site</p>")


def _ecfr(site, tmp_path, extra=()):
    def node(kind, n):
        return {"type": kind, "identifier": n, "reserved": False}
    listing = {"type": "title", "identifier": "29", "children": [
        node("section", "1910.134"), node("section", "1910.135"), node("appendix", "Appendix A to Part 1910"), *(node("section", n) for n in extra)]}
    site.update({"titles.json": json.dumps({"titles": [{"number": 29, "reserved": False, "up_to_date_as_of": "2026-12-22",
                                                        "latest_issue_date": "2026-12-22", "name": "Labor"}]}),
                 "title-29.xml": CFR, "title-29.json": json.dumps(listing)})
    source = ecfr.ECFR(tmp_path)
    return source, list(source.records())


def test_cfr_keeps_subject_groups_tables_and_appendices(site, tmp_path):
    source, laws = _ecfr(site, tmp_path)
    assert [x.citation for x in laws] == ["29 C.F.R. § 1910.134", "29 C.F.R. Appendix A to Part 1910"]
    assert laws[0].heading == "Respiratory protection."
    assert "Wear a respirator." in laws[0].text and "Class | 10" in laws[0].text and "63 FR" not in laws[0].text
    assert source.missing == [] and source.skipped == {"reserved": 1}


def test_a_section_ecfr_lists_but_we_did_not_read_counts_against_coverage(site, tmp_path):
    source, laws = _ecfr(site, tmp_path, extra=["1910.999"])
    assert source.missing == ["29 CFR section 1910.999"]
    assert source.release.expected_sections == len(laws) + 1


RULE = "-" * 75
CONSTITUTION = f"""<html><pre>
Contents
We the People of the United States, do ordain this Constitution.

                               Article I.

    Section 1. All legislative Powers\\1\\ shall be vested in a
Congress.
{RULE}
    \\1\\ An editor's footnote.
{RULE}
    Section 2. The House shall be chosen.

                              Article VII.

    The Ratification of nine States, shall be sufficient.

done in Convention by the Unanimous Consent
                                           G. WASHINGTON
  ARTICLES IN ADDITION TO, AND AMENDMENT OF,

                             Article [II.]

    A well regulated Militia, shall not be infringed.

                       Proposal and Ratification

    The second amendment was ratified.

                             Article [IV.]

    The right of the people.
PROPOSED AMENDMENTS TO THE CONSTITUTION NOT RATIFIED
</pre></html>"""


def test_constitution_leaves_out_footnotes_history_and_signatures(site, tmp_path):
    site["CDOC-110hdoc50.htm"] = CONSTITUTION
    laws = {x.citation: x for x in us_constitution.USConstitution(tmp_path).records()}
    assert list(laws) == ["U.S. Const. pmbl.", "U.S. Const. art. I, § 1", "U.S. Const. art. I, § 2", "U.S. Const. art. VII",
                          "U.S. Const. amend. II", "U.S. Const. amend. IV"]
    assert laws["U.S. Const. art. I, § 1"].text == "Section 1. All legislative Powers shall be vested in a Congress."
    assert laws["U.S. Const. art. VII"].text.endswith("shall be sufficient.")
    assert laws["U.S. Const. amend. II"].text == "A well regulated Militia, shall not be infringed."
    assert laws["U.S. Const. amend. II"].heading == "Second Amendment"


def test_download_retries_a_busy_site_and_never_leaves_half_a_file(monkeypatch, tmp_path):
    replies = iter([503, 200])
    transport = httpx.MockTransport(lambda _: httpx.Response(next(replies), content=b"law"))
    monkeypatch.setattr(fetching.time, "sleep", lambda _: None)
    monkeypatch.setattr(fetching.httpx, "stream",
                        lambda method, url, **kw: httpx.Client(transport=transport).stream(method, url))
    assert fetching.fetch("https://x.test/a", tmp_path / "a").read_bytes() == b"law"
    assert [p.name for p in tmp_path.iterdir()] == ["a"]


def test_a_site_that_takes_its_question_as_json_gets_it(monkeypatch, tmp_path):
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=request.method.encode() + b" " + request.content))
    monkeypatch.setattr(fetching.httpx, "stream",
                        lambda method, url, json, **kw: httpx.Client(transport=transport).stream(method, url, json=json))
    assert fetching.fetch("https://x.test/a", tmp_path / "a", body={"kind": "rules"}).read_text() == 'POST {"kind":"rules"}'
    assert fetching.fetch("https://x.test/b", tmp_path / "b").read_text() == "GET "
