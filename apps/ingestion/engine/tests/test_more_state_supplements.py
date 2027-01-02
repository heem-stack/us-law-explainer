"""Utah, Wyoming, Louisiana, Maine, Vermont and Oregon, on small pages shaped like each state's own."""

from dataclasses import replace

import pytest

from law_engine.sources import more_state_supplements as more
from law_engine.sources.open_state_codes import _MENU
from law_engine.sources.regulation_text import Shelf


@pytest.fixture
def serve(tmp_path):
    def shelf(pages, encoding="utf-8"):
        def fetch(url):
            file = tmp_path / "page"
            file.write_bytes(pages[url].encode(encoding))
            return file
        return Shelf(fetch)
    return shelf


def test_utah_reads_subsections_and_leaves_out_the_history(serve):
    top = "https://le.utah.gov/xcode/"
    section = """<section number="1-2-3"><histories>Enacted 1990</histories><catchline>Leashes.</catchline>
      <subsection number="1-2-3(1)">A dog<subsection number="1-2-3(1)(a)">must be on a leash; or</subsection></subsection></section>"""
    pages = {f"{top}C_1800010118000101.html": '<a href="Title1/1.html?v=C1_1">Title 1</a>',
             f"{top}Title1/C1_1.xml": f'<title number="1"><catchline>Dogs</catchline><chapter number="1-2"><catchline>Leads</catchline>{section}</chapter></title>'}
    (s,) = more.utah(serve(pages))
    assert (s.number, s.name, s.text) == ("1-2-3", "Leashes", "(1) A dog\n(a) must be on a leash; or")
    assert s.url == f"{top}Title1/Chapter2/1-2-S3.html" and [level.num for level in s.path] == ["1", "1-2"]


def test_wyoming_does_not_take_a_cited_number_for_a_section(monkeypatch):
    page = """   1-1-101.  Leashes.

A dog must be on a leash, as provided in W.S.
1-1-102. Cats are free.

   1-1-102.  Repealed by Laws 1990, ch. 5.

   1-1-103.  Cats.

No leash.

CHAPTER 2 - BIRDS
"""
    monkeypatch.setattr(more, "layout", lambda _: page)
    sections = [s for s in more.wyoming(Shelf(lambda url: url)) if s.number.startswith("1-")]
    assert [(s.number, s.name) for s in sections] == [("1-1-101", "Leashes"), ("1-1-102", "Repealed"), ("1-1-103", "Cats")]
    assert sections[0].text.endswith("Cats are free.") and sections[2].text == "No leash."


def test_louisiana_keeps_its_codes_apart(monkeypatch, serve):
    row = "<tr><td><a href='Law.aspx?d={}'>{}</a></td><td><a href='Law.aspx?d={}'>{}</a></td></tr>".format

    class Lists(dict):
        def __missing__(self, url):
            return "<html><body></body></html>"

    toc = "https://legis.la.gov/legis/Laws_Toc.aspx?folder="
    pages = Lists({f"{toc}67": f"<table>{row(1, 'CC 1', 1, 'Sources of law')}</table>", f"{toc}68": f"<table>{row(2, 'CCP 1', 2, 'Jurisdiction')}</table>",
                   f"{toc}77": f"<table>{row(3, 'RS 1', 3, 'GENERAL')}{row(4, 'RS 1:1', 4, 'Short title')}{row(5, 'RS 1:2', 5, '[Blank]')}</table>"})
    found = list(more.louisiana(serve(pages)))
    assert [(s.identifier, s.citation) for s in found] == [("LA:CC:1", "La. C.C. art. 1"), ("LA:CCP:1", "La. C.C.P. art. 1"), ("LA:RS:1:1", "La. R.S. 1:1")]
    page = "<span id='ctl00_PageBody_LabelDocument'><p>CHAPTER 1. DOGS</p><p>§1. Short title</p><p>This is the Dog Law.</p></span>"
    more.louisiana_section(serve({found[2].url: page}), found[2])
    assert (found[2].name, found[2].text, found[2].void) == ("Short title", "This is the Dog Law.", False)


def test_maine_follows_its_titles_and_chapters_and_drops_what_has_ended(serve):
    top = "https://legislature.maine.gov/statutes/"
    title = """<div class="title_heading"><div>Title 7: ANIMALS</div></div><div class="MRSPart_toclist "><h2 class="heading_part">Part 1: AT HOME</h2>
      <div class="MRSChapter_toclist right_nav_repealed"><a href="./title7ch5sec0-1.html">Chapter 5: OLD LEASHES (REPEALED)</a> §1 - §9</div>
      <div class="MRSChapter_toclist "><a href="./title7ch5sec0-2.html">Chapter 5: LEASHES</a> §10 - §19</div></div>"""
    item = "<div class='MRSSection_toclist '><a href='./title7sec{}.html'>7 §{}</a> </div>".format
    chapter = f"""<div class="ch_heading"><div>Title 7, Chapter 5: LEASHES</div></div>{item(10, '10. Length')}{item(11, '11. Color (REPEALED)')}
      <div class="MRSSubChapter_toclist "><h2 class="heading_subchapter">Subchapter 2: COLLARS</h2>
      {item('12-1', '12. Bells (WHOLE SECTION TEXT EFFECTIVE UNTIL 1/01/20)')}{item('12-2', '12. Bells (WHOLE SECTION TEXT EFFECTIVE 1/01/20)')}
      {item(13, '13. Tags (REALLOCATED FROM TITLE 8, SECTION 2)')}</div>"""
    law = "<div class='MRSSection status_current'><h3 class='heading_section'>§10. Length of leash</h3><div>A leash is six feet long.</div><div>SECTION HISTORY</div><div>PL 1990 (NEW).</div></div>"
    pages = {top: '<a href="7/title7ch0sec0.html">7</a>', f"{top}7/title7ch0sec0.html": title, f"{top}7/title7ch5sec0-2.html": chapter, f"{top}7/title7sec10.html": law}
    found = list(more.maine(serve(pages)))
    s = found[0]
    more.maine_section(serve(pages), s)
    assert (s.identifier, s.citation, s.name, s.text) == ("ME:MRS:7:10", "Me. Rev. Stat. tit. 7, § 10", "Length of leash", "A leash is six feet long.")
    more.maine_section(serve({s.url: law.replace("<div>A leash is six feet long.</div>", "").replace("(NEW)", "(RP)")}), again := replace(s))
    assert again.void and not again.text and not s.void
    assert [(level.num, level.name) for level in s.path] == [("7", "Animals"), ("1", "At Home"), ("5", "Leashes")]
    assert [(s.number, s.text) for s in found[1:]] == [("7:11", ""), ("7:12", ""), ("7:12", None), ("7:13", None)]
    assert [(level.kind, level.num) for level in found[-1].path][2:] == [("chapter", "5"), ("subchapter", "2")]


def test_vermont_charters_are_numbered_by_chapter(serve):
    top = "https://legislature.vermont.gov/statutes/"

    class Empty(dict):
        def __missing__(self, url):
            return "<html><body></body></html>"

    pages = Empty({f"{top}title/24APPENDIX": "<a href='/statutes/chapter/24APPENDIX/003'>Chapter 003: CITY OF BARRE</a>",
                   f"{top}fullchapter/24APPENDIX/003": "<ul class='item-list statutes-list'><li><p><b>§ 1. Corporate existence retained</b></p><p>The City stays a city.</p></li></ul>"})
    (s,) = more.vermont(serve(pages))
    assert (s.identifier, s.citation) == ("VT:VSA-APP:24:3:1", "Vt. Stat. Ann. tit. 24 App. ch. 3, § 1")
    assert (s.name, s.text) == ("Corporate existence retained", "The City stays a city.")


def test_oregon_keeps_both_versions_and_drops_repealed_sections_and_headings(monkeypatch, serve):
    monkeypatch.setattr(more, "oregon_chapters", lambda shelf: ["001"])
    page = """<html><body><p>Chapter 1 — Dogs</p><p>1.010 Leashes</p>
      <p><b>1.010 Leashes.</b> A dog must be on a leash.</p>
      <p><b>Note:</b> The amendments become operative January 1, 2030.</p><p><b>1.010.</b> A dog must be on a short leash.</p>
      <p>CATS AND BIRDS</p><p><b>1.020</b> [Repealed by 1990 c.5 §1]</p></body></html>"""
    now, gone = more.oregon(serve({"https://www.oregonlegislature.gov/bills_laws/ors/ors001.html": page}, "cp1252"))
    assert (now.number, now.name, now.path[0].name) == ("1.010", "Leashes", "Dogs")
    assert "on a leash" in now.text and "2030" in now.text and "short leash" in now.text and "CATS" not in now.text
    assert (gone.number, gone.text) == ("1.020", "")


def test_oregons_index_names_only_the_first_chapter_of_a_title(serve):
    pages = {"https://www.oregonlegislature.gov/bills_laws/Pages/ORS.aspx": '"ORS_x0020_Chapter": "Volume 1 Chapters 1-3A"',
             "https://www.oregonlegislature.gov/bills_laws/ors/ors001.html": "<html><body><p>Chapter 1. Dogs</p><p>3A. Cats</p><p>_______</p><p>9. Not a chapter</p></body></html>"}
    assert list(more.oregon_chapters(serve(pages))) == ["001", "003A"]


def test_the_menu_of_vermonts_site_is_not_law():
    assert _MENU.sub("", "A dog must be on a leash.\nStatutes\nVermont Statutes Online\nStatutes Search\nTitle 1\nHome") == "A dog must be on a leash."
