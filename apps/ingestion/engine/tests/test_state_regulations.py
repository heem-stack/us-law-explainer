"""State regulations, on small pages shaped like each state's own."""

import json
import pickle
import zipfile

import httpx
import pytest
from lxml import html

from law_engine import cli, coverage
from law_engine.cli import jobs_for
from law_engine.model import Level
from law_engine.sources import more_state_regulations as more
from law_engine.sources import regulation_sites as sites
from law_engine.sources import state_regulations as sr
from law_engine.sources.constitution_text import html_lines
from law_engine.sources.regulation_text import paragraphs, styled_paragraphs
from law_engine.sources.state_regulations import BOOKS, Shelf, StateRegulations

CHAPTER = (Level("chapter", "1", "Dogs"),)


def shelf():
    return Shelf(fetch=lambda url, *body: pytest.fail(f"asked for {url}"))


def read(reader, *args):
    s = shelf()
    return s, [(r.number, r.heading, r.text) for r in reader(s, *args)]


def test_nevada_leaves_out_history_and_repealed_rules():
    page = html.fromstring("""<html><body>
      <p class="MsoToc1"><a href="#NAC1Sec010">NAC 1.010</a></p><p class="MsoToc1"><a href="#NAC1Sec030">NAC 1.030</a></p>
      <p class="MsoToc1"><a href="NRS-1.html#NRS1Sec5">NRS 1.5</a></p>
      <p class="DocHeading">GENERAL PROVISIONS</p>
      <p class="SectBody"><span class="NACSection">NAC 1.010</span> <span class="NACLead">Leashes. (</span><span class="NRSAuthority">NRS 5.1</span><span class="NACLead">)</span>
        1. A dog must be on a leash.</p>
      <p class="SectBody">2. This does not apply at home.</p><p class="NACSource">(Added by Bd., eff. 1-1-90)</p>
      <p class="SectBody"><span class="NACSection">NAC 1.020</span> <span class="NACLead">Cats.</span> Repealed. (See chapter 2.)</p>
      </body></html>""")
    s = shelf()
    (rule,) = sr.nevada_chapter(s, page, CHAPTER[0], "https://example.gov/NAC-1.html")
    assert (rule.number, rule.text) == ("1.010", "1. A dog must be on a leash.\n2. This does not apply at home.")
    assert rule.path == (CHAPTER[0], Level("part", "", "General Provisions")) and rule.url.endswith("#NAC1Sec010")
    assert s.gone == {"1.020"} and s.listed == {"1.010", "1.030"}  # so 1.030 counts as missing


def test_south_dakota_reads_the_number_and_heading_from_the_text():
    page = """<html><head><title>Article 20:01</title></head><body><p>ARTICLE 20:01</p><p>DOGS</p><p>Chapter</p><p>20:01:01 Leashes.</p></body></html>
      <hr><html><head><title></title></head><body><p>CHAPTER 20:01:01</p><p>LEASHES</p><p>Section</p>
        <p>20:01:01:01 Length.</p><p>20:01:01:02 Repealed.</p><p>20:01:01:03 Color.</p></body></html>
      <hr><html><head><title></title></head><body><p>20:01:01:01. Length. A leash is six feet long.</p><p>Source: 1 SDR 1.</p></body></html>
      <hr><html><head><title>Rule 20:01:01:03 Color.</title></head><body><p>20:09:01:03. Color. A leash is red.</p></body></html>"""
    s, found = read(sr.south_dakota_article, page)
    assert found == [("20:01:01:01", "Length", "A leash is six feet long."), ("20:01:01:03", "Color", "A leash is red.")]
    assert s.gone == {"20:01:01:02"} and s.listed == {"20:01:01:01", "20:01:01:03"}


def test_minnesota_puts_a_subparts_number_heading_and_words_on_one_line():
    page = html.fromstring("""<html><body><table><tr><td><a href="#rule.1.0100">1.0100</a></td><td>LEASHES.</td></tr>
      <tr><td><a href="#rule.1.0200">1.0200</a></td><td>[Repealed, 1 SR 1]</td></tr></table>
      <div class="part" id="rule.1.0100"><h1 class="shn">1.0100 LEASHES FOR DOGS.</h1>
        <div class="subp"><h2 class="subp_no">Subp. 2.</h2><h3 class="headnote">Length.</h3><p>Six feet.</p></div></div></body></html>""")
    s, found = read(sr.minnesota_chapter, page, CHAPTER)
    assert found == [("1.0100", "Leashes for Dogs", "Subp. 2. Length. Six feet.")]
    assert (s.listed, s.gone) == ({"1.0100"}, {"1.0200"})


def test_virginia_leaves_out_authority_history_and_lists_of_forms():
    page = """<html><body><article id='admincode'><h2>Chapter 1</h2>
      <p class=vacno>1VAC20-10-20. Leashes.</p><div><p><b>1VAC20-10-20. Leashes.</b></p><p>A. A dog must be on a leash.</p>
      <p class="auth">Statutory Authority</p><p class="history">Derived from...</p>
      <p class="vacno">1VAC20-10-30. (Repealed.)</p><p class="vacno">FORMS (1VAC20-10)</p><p>Form A</p></article></body></html>"""
    s = shelf()
    (rule,) = sr.virginia_chapter(s, page, CHAPTER, "https://example.gov/chapter10")
    assert (rule.number, rule.heading, rule.text) == ("1VAC20-10-20", "Leashes", "A. A dog must be on a leash.")
    assert rule.url == "https://example.gov/chapter10/section20/" and s.gone == {"1VAC20-10-30"}


def test_kentucky_skips_proposed_rules_and_expired_ones(tmp_path):
    site = "https://apps.legislature.ky.gov/law/kar/titles"
    item = '<a href="{}"><span class="kar-name">{}</span><span class="kar-status">{}</span></a>'
    rule = '<div id="regular-content"><div class="regulation-content"><h1>x</h1><div><p><b class="headers">Section 1.</b> {}</p></div></div></div>'
    pages = {
        f"{site}.htm": item.format("001", "Animals", "Current"),
        f"{site}/001/": item.format("002", "Dogs", "Current"),
        f"{site}/001/002/": item.format("/law/kar/titles/001/002/010/352/", "Leashes.", "Current")
        + item.format("/law/kar/titles/001/002/010/REG/", "Leashes.", "Proposed") + item.format("/law/kar/titles/001/002/020/", "Virus.", "Current")
        + item.format("/law/kar/titles/001/002/010/EE/", "Leashes.", "EmergencySuperseded") + item.format("/law/kar/titles/001/002/030/", "Cats.", "Recodified"),
        f"{site}/001/002/010/352/": rule.format("A dog <del>may</del>must be <span data-removed='1'>kept </span>on a leash."),
        f"{site}/001/002/020/": rule.format("Not available"),
    }

    def fetch(url):
        path = tmp_path / str(list(pages).index(url))
        path.write_text(f"<html><body><nav class='kar-nav-list'>{pages[url]}</nav>{pages[url]}</body></html>")
        return path

    s = Shelf(fetch)
    (found,) = sr.kentucky(s)
    assert (found.number, found.text) == ("1 KAR 2:010", "Section 1. A dog must be on a leash.")
    assert s.gone == {"1 KAR 2:020"}


def test_north_dakota_does_not_take_a_wrapped_sentence_for_a_rule():
    page = """CHAPTER 1-01-01
LEASHES
Section
1-01-01-01    Length
1-01-01-02    Color [Repealed]

    1-01-01-01. Length.

    A leash is six feet long, unless the owner has an exemption under section
1-01-01-02. If the owner is over
seventy, it can be longer. A longer leash must meet the requirements of section
    1-01-01-02. The owner must:

    History: Effective January 1, 1990.
"""
    s, found = read(sr.north_dakota_chapter, page, (Level("chapter", "1-01-01", "Leashes"),), "https://example.gov/1.pdf")
    assert found == [("1-01-01-01", "Length", "A leash is six feet long, unless the owner has an exemption under section 1-01-01-02. If the owner is over seventy, it can be longer. A longer leash must meet the requirements of section 1-01-01-02. The owner must:")]
    assert (s.listed, s.gone) == ({"1-01-01-01"}, {"1-01-01-02"})


def test_iowa_reads_word_files_and_keeps_a_rules_form_with_it(tmp_path):
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    p = lambda bold, plain="": f"<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>{bold}</w:t></w:r><w:r><w:t>{plain}</w:t></w:r></w:p>"  # noqa: E731
    body = (p("21—1.1(159) Leashes.", " A dog must be on a leash.") + p("", "[Filed 1/1/90]") + p("21—1.1", "(159) FORM") + p("21—1.2(159) Cats.", " Reserved."))
    with zipfile.ZipFile(tmp_path / "c", "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body>{body}</w:body></w:document>')
    s, found = read(sr.iowa_chapter, sr.word_paragraphs(tmp_path / "c"), (Level("agency", "21", "Agriculture"), Level("chapter", "1", "Dogs")), "u")
    assert found == [("21-1.1", "Leashes", "A dog must be on a leash.\n21—1.1(159) FORM")]
    assert s.gone == {"21-1.2"}


def test_south_carolina_leaves_out_contents_and_history():
    page = """
REG.
1–1. Leashes.
1–2. Cats.

1–1.     Leashes.
  A. A dog must be on a leash.
  B. This does not apply at home.

HISTORY: Added by State Register Volume 1, eff
January 1, 1990.

1–2.     Cats. (Statutory Authority: 1976 Code § 1–1)
  Repealed by State Register.
"""
    s, found = read(sr.south_carolina_chapter, page, CHAPTER[0], "https://example.gov/1.pdf")
    assert found == [("1-1", "Leashes", "A. A dog must be on a leash.\nB. This does not apply at home.")]
    assert (s.listed, s.gone) == ({"1-1", "1-2"}, {"1-2"})


@pytest.fixture()
def iowa_book(monkeypatch, tmp_path):
    def load(expected, *rules, listed=()):
        def reader(s):
            s.listed.update(listed)
            return iter(rules)

        monkeypatch.setitem(BOOKS, "IA", sr.Book(reader, "Iowa Administrative Code", "Iowa", "https://example.gov", "Iowa Admin. Code r. {}", expected))
        return StateRegulations(tmp_path, "IA")

    return load


RULE = sr.Rule("1-1.1", "Leashes", "A dog must be on a leash.", CHAPTER, "https://example.gov/1")
LATER = sr.Rule("1-1.1", "Leashes", "From 2030, a dog must be on a red leash.", CHAPTER, "https://example.gov/1")


def test_a_rule_the_state_lists_and_we_did_not_find_counts_as_expected(iowa_book):
    source = iowa_book(2, RULE, LATER, RULE, listed={"1-1.1", "1-1.2"})
    assert source.missing == ["1-1.2"] and source.release.expected_sections == 3
    assert [r.citation for r in source.records()] == ["Iowa Admin. Code r. 1-1.1", "Iowa Admin. Code r. 1-1.1 [2]"]
    assert [r.identifier for r in source.records()] == ["reg:1-1.1", "reg:1-1.1 [2]"]


def test_a_changed_site_stops_the_load(iowa_book):
    with pytest.raises(ValueError, match="layout may have changed"):
        iowa_book(100, RULE)


def test_a_page_the_site_lists_but_does_not_serve_is_reported():
    def fetch(url):
        raise httpx.HTTPStatusError("", request=httpx.Request("GET", url), response=httpx.Response(status))

    s = Shelf(fetch)
    status = 404
    assert s.get("https://example.gov/x") is None and s.unread == ["https://example.gov/x"]
    status = 503  # may work later, so the load must not go on without it
    with pytest.raises(httpx.HTTPStatusError):
        s.get("https://example.gov/y")


@pytest.mark.parametrize("text, gone", [
    ("Reserved", True), ("[Repealed, 1 SR 1]", True), ("Rescinded ARC 1568C, IAB 8/6/14, effective 9/10/14.", True), ("Transferred by State Register Volume 39", True),
    ("[Number not yet utilized.]", True), ("Renumberd as KRS 286.8-220", True), ("Recompiled as KRS 421.225", True),
    ("Reserved parking.", False), ("Expired license or registration", False), ("Suspended and revoked licenses", False),
])
def test_a_repealed_rule_is_not_a_rule_about_expired_licenses(text, gone):
    assert bool(sr.GONE.match(text)) == gone


def test_washington_leaves_out_history_and_notes():
    page = """<div id='contentWrapper'><table><tr><td><a href="#1-10-010">HTML</a></td></tr></table>
      <a name='1-10-010'></a><h3>1-10-010</h3><h3>Leashes.</h3><div><div>(1) A dog must be on a leash.</div></div>
      <div style="margin-top:15pt;margin-bottom:0pt;">[Statutory Authority: RCW 1.1. WSR 1.]</div>
      <a name='1-10-020'></a><h3>1-10-020</h3><h3>Repealed.</h3><div>See Disposition Table.</div></div>"""
    s, found = read(more.washington_chapter, page, CHAPTER)
    assert found == [("1-10-010", "Leashes", "(1) A dog must be on a leash.")]
    assert (s.listed, s.gone) == ({"1-10-010"}, {"1-10-020"})


def test_alaska_keeps_the_article_and_skips_repealed_rules():
    page = """<b><a name="1.10 article1"></a>Article 1<br>Dogs.</b>
      <b><a name="1.10.010"></a><a>1 AAC 10.010. Leashes</b></a></b>\n(a) A dog must be on a leash.\n
      <b><a name="1.10.020"></a><a>1 AAC 10.020. Cats</b></a></b>\nRepealed 1/1/90."""
    s = shelf()
    (rule,) = more.alaska_chapter(s, page, CHAPTER)
    assert (rule.number, rule.heading, rule.text) == ("1 AAC 10.010", "Leashes", "(a) A dog must be on a leash.")
    assert rule.path[-1] == Level("article", "1", "Dogs") and s.gone == {"1 AAC 10.020"}


def test_louisiana_starts_after_the_contents_and_follows_the_parts():
    page = [("TOC", "Part I. Dogs"), ("TOC", "§101. Leashes"), ("TOC", "§103. Repealed."), ("Title2", "Dogs"),
            ("Part", "Part I. Dogs"), ("Chapter", "Chapter 1. Leashes"), ("Section", "§101. Leashes"), ("A", "A. A dog must be on a leash, see"),
            ("A", "§103 of this Part."), ("AuthorityNote", "AUTHORITY NOTE: R.S. 1:1."), ("Section", "§103. Cats"), ("A", "Repealed.")]
    s = shelf()
    (rule,) = more.louisiana_title(s, page, "1", "https://example.gov/01.docx")
    assert (rule.number, rule.heading, rule.text) == ("1:I.101", "Leashes", "A. A dog must be on a leash, see\n§103 of this Part.")
    assert [level.label for level in rule.path] == ["Title 1", "Part I", "Chapter 1"]
    assert (s.listed, s.gone) == ({"1:I.101"}, {"1:I.103"})


def test_rhode_island_numbers_a_rule_by_the_part_it_is_in():
    page = html.fromstring("""<html><body><p class="RICRHeading1">1.1<span>0</span> Leashes.</p><section><p>A.A dog must be on a leash.</p><p>2.10.1Length</p></section>
      <p class="RICRHeading1">1.11 Reserved</p><section></section></body></html>""")
    s = shelf()
    (rule,) = more.rhode_island_part(shelf=s, page=page, names={"240": "Dogs"}, url="https://example.gov/regulations/Part/240-00-05-2", name="Leashes")
    assert (rule.number, rule.heading, rule.text) == ("240-RICR-00-05-2.10", "Leashes", "A. A dog must be on a leash.\n2.10.1 Length")
    assert s.gone == {"240-RICR-00-05-2.11"}


def test_missouri_tells_a_rule_from_a_citation_by_its_type():
    def line(page, top, text, bold=False, italic=False, left=50):
        return more._Line(page, top, left, left + 200, 12, bold, italic, text)

    lines = [
        line(0, 300, "1 CSR 10-1.010 Leashes ........3", True), line(0, 330, "1 CSR 10-1.020 Cats (Rescinded May 1, 1990) ....3", True),
        line(1, 130, "Title 1—DOGS", True), line(1, 160, "1 CSR 10-1.010 Leashes for", True), line(1, 175, "Dogs", True),
        line(1, 205, "PURPOSE: This rule keeps dogs safe.", italic=True), line(1, 235, "PUBLISHER’S NOTE: The secretary of", italic=True), line(1, 250, "state says so.", italic=True),
        line(1, 280, "(1) A dog must be on a leash, as author-"), line(1, 295, "1 CSR 10-1.020 says, and the leash"), line(1, 310, "must be red."),
        line(1, 340, "(A) A red leash is one that is author-", left=62), line(1, 355, "ized by the state."), line(1, 370, "AUTHORITY: section 1, RSMo 2016.", italic=True),
        line(1, 400, "1 CSR 10-1.020 Cats", True), line(1, 415, "(Rescinded May 1, 1990)"),
    ]
    path = (Level("title", "1", "Dogs"), Level("division", "10", "Dogs"), Level("chapter", "1", "Dogs"))
    s = shelf()
    (rule,) = more.missouri_chapter(s, lines, path, "https://example.gov/1c10-1.pdf")
    assert (rule.number, rule.heading) == ("1 CSR 10-1.010", "Leashes for Dogs")
    assert rule.text == ("PURPOSE: This rule keeps dogs safe.\n(1) A dog must be on a leash, as author- 1 CSR 10-1.020 says, and the leash must be red.\n"
                         "(A) A red leash is one that is authorized by the state.")
    assert (s.listed, s.gone) == ({"1 CSR 10-1.010"}, {"1 CSR 10-1.020"})


def test_kansas_and_montana_libraries_are_unpacked_when_ready(tmp_path, monkeypatch):
    """The site packs a part of its library on request; the reader waits for it."""
    asked = []

    def fetch(url, *body):
        asked.append((url.rpartition("/sections/")[2], *body))
        path = tmp_path / str(len(asked))
        if url.endswith("/download"):
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("1 Dogs/1.2 Leashes/rule.pdf", "pdf")
                z.writestr("readme.txt", "")
        else:
            path.write_text(json.dumps({"uuid": "job", "status": "COMPLETED" if "look=2" in url else "PENDING"}))
        return path

    found = [(folders, pdf.read_text()) for folders, pdf in sites._library(Shelf(fetch), "https://example.gov/c", {"uuid": "part"})]
    assert found == [(["1", "1.2"], "pdf")]
    assert asked == [("part/exports?includeNotEffective=false&exportType=ZIP", {}), ("part/exports/job?look=1",), ("part/exports/job?look=2",), ("part/exports/job/download",)]


def test_montana_leaves_out_what_follows_the_rule():
    s, found = read(sites.montana_rule, "1.2.101   LEASHES\n\n    (1) A dog must be on a leash.\n\n    Authorizing statute(s): 1-1-1, MCA\n    History: NEW, 1990.", CHAPTER, "u")
    assert found == [("1.2.101", "Leashes", "(1) A dog must be on a leash.")]


def test_a_montana_rule_that_starts_in_the_line_of_its_heading():
    s, found = read(sites.montana_rule, "1.2.102   DEFINITIONS OF DOG TERMS For the purpose of this chapter, a leash is a strap.\n\n    History: NEW, 1990.", CHAPTER, "u")
    assert found == [("1.2.102", "Definitions of Dog Terms", "For the purpose of this chapter, a leash is a strap.")]


@pytest.mark.parametrize("body, want", [
    ("“Dog” means an animal that barks. (Authorized by K.S.A. 1-1.)", ("Dog", "“Dog” means an animal that barks.")),
    ("(Authorized by K.S.A. 1-1; effective May 1, 1980; revoked May 1, 1990.)", None),
    ("Leashes. (a) A dog must be on a leash.\n    (b) The leash must be red.\n    (Authorized by K.S.A. 1-1; effective May 1, 1990.)", ("Leashes", "(a) A dog must be on a leash.\n(b) The leash must be red.")),
    ("Each dog that is taken out in public shall be on a leash. (Authorized by K.S.A. 1-1.)", ("", "Each dog that is taken out in public shall be on a leash.")),
    ("This rule and regulation shall be revoked on and after May 1, 1990. (Authorized by K.S.A. 1-1.)", None),
])
def test_kansas_rules_with_a_heading_without_one_and_revoked(body, want):
    s, found = read(sites.kansas_rule, f"Article 2.—DOGS\n\n    1-2-3. {body}\n\n***Authenticated***", CHAPTER, "u")
    assert found == ([("1-2-3", *want)] if want else []) and s.gone == (set() if want else {"1-2-3"})


def test_idaho_takes_the_case_of_a_heading_from_the_contents_and_leaves_cited_numbers_alone():
    page = """                         Table of Contents
000. Legal Authority. ............................ 3
001. -- 009. (Reserved) .......................... 3
010. Leashes And
 Collars. ....................................... 3
011. Cats. ...................................... 3

000.   LEGAL AUTHORITY.
Section 1-1, Idaho Code. (7-1-24)

001. -- 009.   (RESERVED)

010.   LEASHES AND COLLARS.
A dog must be on a leash, as Section

999. This number is only cited. (7-1-24)

011.   CATS. A cat needs no leash. (7-1-24)
"""
    s, found = read(sites.idaho_chapter, page, (Level("chapter", "01.02.03", "Dogs"),), "u")
    assert [(n, h) for n, h, _ in found][:2] == [("01.02.03.000", "Legal Authority"), ("01.02.03.010", "Leashes And Collars")]
    assert found[0][2] == "Section 1-1, Idaho Code." and s.listed == {"01.02.03.000", "01.02.03.010", "01.02.03.011"}


def test_indiana_leaves_out_authority_and_history():
    page = html.fromstring("""<div><h1 id="a">ARTICLE 1. DOGS</h1><h2 id="b">Rule 2. Leashes</h2><h3 id="c">10 IAC 1-2-1 T Length</h3><p>Authority: IC 1-1</p>
      <p>Affected: IC 1-2</p><p>Sec. 1. A leash is six feet long.</p><p>(Dog Board; 10 IAC 1-2-1; filed May 1, 1990)</p>
      <h3 id="d">10 IAC 1-2-2 Color (Repealed)</h3><p>(Dog Board; 10 IAC 1-2-2; filed May 1, 1990)</p></div>""")
    s = shelf()
    (rule,) = sites.indiana_article(s, page, CHAPTER, "u")
    assert (rule.number, rule.heading, rule.text) == ("10 IAC 1-2-1", "Length", "A leash is six feet long.")
    assert rule.path[-1] == Level("rule", "2", "Leashes") and rule.url == "u#c" and s.gone == {"10 IAC 1-2-2"}


def test_nebraska_splits_a_chapter_at_its_own_section_numbers():
    page = """<p>TITLE 1</p><p>CHAPTER 2 DOGS</p><p>001. <u>LEASHES</u>. A dog must be on a leash.</p><p>001.01 The leash must be red.</p>
      <p>002. “Cat” means an animal that needs no leash.</p><p>003. REPORTS.</p><p>The owner files Form 1.</p>"""
    path = (Level("title", "1", "Animals"), Level("chapter", "2", "Dogs"))
    s, found = read(sites.nebraska_chapter, page, path, "u")
    assert found == [("1 NAC 2-001", "Leashes", "A dog must be on a leash.\n001.01 The leash must be red."),
                     ("1 NAC 2-002", "Cat", "“Cat” means an animal that needs no leash."), ("1 NAC 2-003", "Reports", "The owner files Form 1.")]
    nameless = (path[0], Level("chapter", "Appendix A", ""))
    assert read(sites.nebraska_chapter, "<p>All dogs wear leashes.</p>", nameless, "u")[1] == [("1 NAC Appendix A", "", "All dogs wear leashes.")]


def test_utah_joins_a_long_heading_and_leaves_out_what_follows_the_key():
    page = """R1. Animals, Administration.
R1-2. Dogs.
R1-2-1. Authority.
   This rule is allowed by law.
R1-2-2. The Length, Color, Weight and Breaking Strength of Each Leash That a
Dog Must Wear.
   (1) A leash is six feet long.

KEY: dogs
R1-2-3. Not a section.
"""
    path = (Level("title", "R1", ""), Level("rule", "R1-2", "Dogs"))
    s = shelf()
    found = list(sites.utah_rule(s, page, path, "u"))
    assert [(r.number, r.text) for r in found] == [("R1-2-1", "This rule is allowed by law."), ("R1-2-2", "(1) A leash is six feet long.")]
    assert found[1].heading.endswith("a Dog Must Wear") and found[0].path[0] == Level("title", "R1", "Animals, Administration")


def test_delaware_drops_the_register_dates():
    page = html.fromstring("<div><p>1.0 Leashes</p><p>1.1 A dog must be on a leash.</p><p>9 DE Reg. 100 (01/01/06)</p><p>2.0 Cats</p><p>2.1 A cat needs no leash.</p><p>3.0 It is unlawful to walk a cat.</p></div>")
    s, found = read(sites.delaware_regulation, page, (Level("title", "3", "Agriculture"), Level("regulation", "101", "Dogs")), "u")
    assert found == [("3 Del. Admin. Code 101-1.0", "Leashes", "1.1 A dog must be on a leash."), ("3 Del. Admin. Code 101-2.0", "Cats", "2.1 A cat needs no leash."),
                     ("3 Del. Admin. Code 101-3.0", "Dogs", "It is unlawful to walk a cat.")]


def test_florida_tells_the_contents_from_the_rules():
    page = "CHAPTER 1A-1\nDOGS\n1A-1.001\tLeashes\n1A-1.002\tCats (Repealed)\n1A-1.003\tBirds\n\n1A-1.001 Leashes.\n(1) A dog must be on a leash.\nRulemaking Authority 1.01 FS. History–New 1-1-90.\n1A-1.002 Cats.\nRulemaking Authority 1.01 FS. History–New 1-1-90, Repealed 1-1-99."
    s, found = read(sites.florida_chapter, page, (Level("title", "1A", ""), Level("chapter", "1A-1", "Dogs")), "u")
    assert found == [("1A-1.001", "Leashes", "(1) A dog must be on a leash.")]
    assert (s.listed, s.gone) == ({"1A-1.001", "1A-1.003"}, {"1A-1.002"})
    # A line of the contents set without a tab is still the contents.
    s, found = read(sites.florida_chapter, page.replace("1A-1.001\t", "1A-1.001 "), (Level("title", "1A", ""), Level("chapter", "1A-1", "Dogs")), "u")
    assert found == [("1A-1.001", "Leashes", "(1) A dog must be on a leash.")]


def test_a_rich_text_file_gives_its_words_without_its_fonts():
    page = r"{\rtf1\ansi{\fonttbl{\f0 Times;}}{\*\note x}\pard 1A-1.001\tab Leashes\par The \'93dog\'94 \u8217?s leash\~is \{red\}\par\n}".replace("\\par\\n", "\\par\n")
    assert sites.rich_text(page) == "1A-1.001\tLeashes\nThe “dog” ’s leash is {red}\n"


def test_a_hyphenated_word_split_between_lines_keeps_its_hyphen_when_the_page_has_it_elsewhere():
    page = "A community-based group may ask, if a commu-\nnity-\nbased one can, and a community-\nbased one too. This is the regu-\nlation."
    assert "community-based one too" in " ".join(paragraphs(page, indented=True))
    assert paragraphs(page, indented=True)[-1].endswith("the regulation.")


def test_every_book_was_checked_and_has_its_link():
    urls = {j["code"]: j.get("regulations_url") for j in coverage.catalog()}
    assert all(book.rules and urls[code] for code, book in BOOKS.items())


def test_regulations_can_be_asked_for():
    assert jobs_for(["regulations"])[0] == [f"{c}-regulations" for c in BOOKS]
    assert jobs_for(["IA"])[0] == ["IA-statutes", "IA-constitution", "IA-regulations"]


MICHIGAN = """                    DEPARTMENT OF DOGS

(By authority conferred on the director by section 5 of 1978 PA 368, MCL 1.5)


              PART 1. LEASHES

R 18.351 Definitions.
 Rule 1. (1) As used in these rules, "leash" has the meaning given in
R 18.352 Length of a leash, or in
R 18.353(2).
   (a) "Dog" means a dog.

 History: 1979 AC.



                                            Page 1
                                    Courtesy of Michigan Administrative Rules
\fR 18.352 Length of a leash; exceptions for small dogs and for
puppies.
 Rule 2 (1) A leash is six feet long.

 History: 1979 AC; 2013 AACS.


R 18.353 Rescinded.

 History: 1979 AC; 2013 AACS.


R 18.353a "Collar" explained.
  Rule 3a. A collar is worn on the neck.

 History: 2013 AACS.
"""


def test_michigan_tells_a_rule_from_a_mention_of_one():
    s, found = read(sites.michigan_rules, MICHIGAN, CHAPTER, "https://example.gov/file.pdf")
    assert found == [
        ("18.351", "Definitions", '(1) As used in these rules, "leash" has the meaning given in R 18.352 Length of a leash, or in R 18.353(2).\n(a) "Dog" means a dog.'),
        ("18.352", "Length of a leash; exceptions for small dogs and for puppies", "(1) A leash is six feet long."),
        ("18.353a", '"Collar" explained', "A collar is worn on the neck."),
    ]
    assert s.gone == {"18.353"}


def test_an_error_page_in_place_of_a_michigan_file_counts_as_unread(tmp_path):
    pages = {
        "AdminCode": "<select name='Department'><option value='Select Department'>x</option><option value='Dogs'>Dogs</option></select>",
        "Bureau=All": "<table id='tblSearch'><tbody><tr><td>All</td><td>Leashes</td><td><a href='/AdminCode/Get?FileName=R 1.pdf'>x</a></td></tr></tbody></table>",
        "R%201.pdf": "<html>Something went wrong</html>",
    }

    def fetch(url, *body):
        path = tmp_path / "page"
        path.write_text(next(v for k, v in pages.items() if url.endswith(k)))
        return path

    s = Shelf(fetch)
    assert list(sites.michigan(s)) == [] and s.unread == ["https://ars.apps.lara.state.mi.us/AdminCode/Get?FileName=R%201.pdf"]


def test_west_virginia_reads_the_sections_and_skips_the_contents():
    page = """64CSR12
        TITLE 64
        §64-12-1. General.
        §64-12-2. Leashes.

        '64-12-1.  General.
           1.1.  Scope. -- This rule is about dogs. See
           §64-12-2 of this rule.
        §64-12-2.\tLeashes.
           2.1.  A leash is six feet long.
        §64-12-3.  Reserved.
        """
    path = (Level("title", "64", "Health"), Level("series", "12", "Dogs"))
    s, found = read(sites.west_virginia_series, page, path, "https://example.gov/view")
    assert found == [
        ("64-12-1", "General", "1.1. Scope. -- This rule is about dogs. See\n§64-12-2 of this rule."),
        ("64-12-2", "Leashes", "2.1. A leash is six feet long."),
    ]
    assert s.gone == {"64-12-3"}


def test_west_virginia_word_files_with_special_hyphens_and_unnumbered_sections():
    dogs, cats, birds = ((Level("title", "64", "Health"), Level("series", n, name)) for n, name in (("12", "Dogs"), ("13", "Cats"), ("14", "Birds")))
    page = "\uf0a7 64\u201112\u20111. General.\nThis rule is about dogs.\n64 - 12 - 2, as amended, is about leashes.\n"
    s, found = read(sites.west_virginia_series, page, dogs, "https://example.gov/view")
    assert [f[0] for f in found] == ["64-12-1"] and found[0][2].endswith("is about leashes.")
    s, found = read(sites.west_virginia_series, "TITLE 64 SERIES 13\nThis series is repealed.", cats, "https://example.gov/view")
    assert not found and s.gone == {"64-13-1"}
    s, found = read(sites.west_virginia_series, "General.\n" + "A bird needs no leash. " * 40, birds, "https://example.gov/view")
    assert [f[:2] for f in found] == [("64-14", "Birds")]  # the whole series, whose sections have no numbers


def test_words_struck_out_of_a_law_are_left_out(tmp_path):
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    run = lambda text, mark="": f"<w:r><w:rPr>{mark}</w:rPr><w:t xml:space='preserve'>{text}</w:t></w:r>"  # noqa: E731
    with zipfile.ZipFile(tmp_path / "a.docx", "w") as z:
        z.writestr("word/document.xml", f"<w:document {w}><w:body><w:p>{run('A dog ')}{run('may ', '<w:strike/>')}{run('must be on a ', '<w:strike w:val=\"0\"/>')}"
                                        "<w:r><w:t>six</w:t><w:noBreakHyphen/><w:t>foot leash.</w:t></w:r></w:p></w:body></w:document>")
    assert [words for _, words in styled_paragraphs(tmp_path / "a.docx")] == ["A dog must be on a six-foot leash."]
    page = b"""<html><head><style>.old1 {color: red; text-decoration: line-through}</style></head><body>
      <p>A dog <s>may</s><span style="text-decoration: line-through">can</span><b class="x old1">should</b>must be on a leash.</p></body></html>"""
    assert html_lines(page) == ["A dog must be on a leash."]
    assert sites.rich_text(r"{\rtf1 A dog {\strike may }\strike can \strike0 must be on a leash.}") == "A dog must be on a leash."


def test_arkansas_walks_down_to_each_rule_and_skips_appendices(tmp_path):
    unit = lambda kind, number, **more: {"nodeType": kind, "nodeNumber": number, "nodeText": f"{kind} NAME", "nodeCitation": None, "hasChildren": True,  # noqa: E731
                                         "titleID": 3, "chapterID": None, "subchapterID": None, "partID": None, "subpartID": None, "sectionID": None} | more
    rule = lambda n, name: unit("SECTION", str(n), hasChildren=False, nodeCitation=f"3 CAR § 1-10{n}", nodeText=name, chapterID=15, subchapterID=19, partID=12, subpartID=70, sectionID=n)  # noqa: E731
    answers = {
        "TITLE": [unit("TITLE", "3"), unit("TITLE", "4", titleID=4, hasChildren=False)],
        "CHAPTER": [unit("CHAPTER", "I", chapterID=15)],
        "SUBCHAPTER": [unit("SUBCHAPTER", "A", chapterID=15, subchapterID=19)],
        "PART": [unit("PART", "1", chapterID=15, subchapterID=19, partID=12)],
        "SUBPART": [unit("SUBPART", "1", chapterID=15, subchapterID=19, partID=12, subpartID=70), unit("APPENDIX", "1", hasChildren=False)],
        "SECTION": [rule(1, "Leashes"), rule(2, "Reserved")],
    }

    def fetch(url):
        path = tmp_path / str(len(list(tmp_path.iterdir())))
        if "TreeViewData" in url:
            path.write_text(json.dumps(answers[url.split("levelType=")[1].split("&")[0]]))
        else:
            words = "<p>3 CAR § 1-101. Leashes.</p><p>(a) A dog must be on a leash.</p><p>(b) At home it need not be.</p>" if url.endswith("sectionID=1") else ""
            path.write_text(f"<html><body><h1>x</h1><div id='docxContent'>{words}</div><p>Notes</p></body></html>")
        return path

    s = Shelf(fetch)
    (found,) = sites.arkansas(s)
    assert (found.number, found.heading, found.text) == ("3 CAR § 1-101", "Leashes", "(a) A dog must be on a leash.\n(b) At home it need not be.")
    assert [level.num for level in found.path] == ["3", "I", "A", "1", "1"] and s.gone == {"3 CAR § 1-102"}
    assert found.url.endswith("levelType=section&titleID=3&chapterID=15&subChapterID=19&partID=12&subPartID=70&sectionID=1")


def test_a_washington_chapter_too_long_for_the_site_is_read_by_section(tmp_path):
    def fetch(url):
        if url.endswith("full=true"):
            raise httpx.HTTPStatusError("too long", request=None, response=httpx.Response(500))
        page = tmp_path / str(len(list(tmp_path.iterdir())))
        cite = url.partition("cite=")[2]
        page.write_text({
            "": "<table><tr><td><a href='default.aspx?cite=1'>Title 1</a></td><td>Dogs</td></tr></table>",
            "1": "<div id='contentWrapper'><table>" + 2 * "<tr><td><a href='default.aspx?cite=1-02'>1-02</a></td><td>Leashes.</td></tr>" + "</table></div>",
            "1-02": "<div id='contentWrapper'><table><tr><td>x</td><td>1-02-010</td><td>Length.</td></tr></table></div>",
            "1-02-010": "<div id='contentWrapper'><div>A leash must be short.</div><div id=\"ContentPlaceHolder1_x\">Site menu</div></div>",
        }[cite])
        return page

    s = Shelf(fetch)
    assert [(r.number, r.heading, r.text) for r in more.washington(s)] == [("1-02-010", "Length", "A leash must be short.")]
    assert s.listed == {"1-02-010"} and not s.unread


def test_arkansas_reads_past_misprints_and_knows_a_repealed_rule():
    def read(heading, page):
        s = Shelf(None)
        item = {"nodeCitation": "12 CAR § 1-129", "nodeText": heading}
        return s, list(sites.arkansas_rule(s, html.fromstring(f"<html><body>{page}</body></html>"), item, (), "u"))

    s, (rule,) = read("Right to carry", "<div id='docxContent'><p>12 CAR § 12-129. Right to carry.</p><p>An officer may.</p></div>")
    assert rule.text == "An officer may."
    s, (rule,) = read("Review\t(a) It is reviewed.", "<div id='docxContent'><p>12 CAR § 1-129. Review</p><p>(b) It is final.</p></div>")
    assert (rule.heading, rule.text) == ("Review", "(a) It is reviewed.\n(b) It is final.")
    s, rules = read("Transfers [Reserved]", "<div id='docxContent'><p>12 CAR § 1-129. Transfers [Reserved]</p></div>")
    assert not rules and s.gone == {"12 CAR § 1-129"} and not s.listed
    s, rules = read("Turf", "<div class='tab-content'><p>12 CAR § 1-129, concerning turf, was repealed by Ark. R. 2026-160.</p></div>")
    assert not rules and s.gone == {"12 CAR § 1-129"}
    s, rules = read("Turf", "<div class='tab-content'><p>Authority: Arkansas Code</p></div>")
    assert not rules and s.listed == {"12 CAR § 1-129"}  # no words and no reason: missing


def test_a_site_that_refuses_stops_only_its_own_load(monkeypatch, tmp_path):
    request = httpx.Request("GET", "https://example.test/rules")

    def refused(*_):
        raise httpx.HTTPStatusError("403 Forbidden", request=request, response=httpx.Response(403, request=request))

    monkeypatch.setattr(cli, "source", refused)
    with pytest.raises(OSError, match="403 Forbidden") as error:
        cli.load_one(tmp_path, "UT-regulations", 0.05)
    assert "403 Forbidden" in str(pickle.loads(pickle.dumps(error.value)))  # it can travel between processes
