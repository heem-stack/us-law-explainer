"""Sections that our main source leaves out, read from each state's own site."""

import json
from pathlib import Path

import pytest
from test_engine import _edition, _row, conn  # noqa: F401  (conn is a fixture)

from law_engine.loader import load
from law_engine.model import Level
from law_engine.sources import state_supplements as ss
from law_engine.sources.open_state_codes import OpenStateCodes
from law_engine.sources.regulation_text import Shelf

TITLE = (Level("title", "1", "Courts"),)


def site(monkeypatch, *sections, read=None, listed=0):
    entry = ss.Site(lambda shelf: iter(sections), read, "Wyoming Statutes", "Wyoming Legislature", "https://wyo.test", "WY:{}", "Wyo. Stat. § {}", listed)
    monkeypatch.setitem(ss.SITES, "WY", entry)


def section(n, text="Official text.", name="Heading"):
    return ss.Section(str(n), name, f"https://wyo.test/{n}", TITLE, text)


def test_missing_sections_are_added_after_their_neighbours_and_nothing_held_is_replaced(monkeypatch, tmp_path):
    _edition(tmp_path, [_row(1), _row(3), _row(9)])
    site(monkeypatch, section(1), section(2), section(3), section(4, "", "Repealed"), section(5, "Repealed by Laws 1990."), section(9), section(10), section(10, "As of 2030."))
    source = OpenStateCodes(tmp_path, "WY")
    records = list(source.records())
    assert [r.citation for r in records] == [f"Wyo. Stat. § {n}" for n in ("1", "2", "3", "9", "10", "10 [2]")]
    assert [r.source_id for r in records] == [None, "wy-statutes-official", None, None, "wy-statutes-official", "wy-statutes-official"]
    assert records[0].text == "Texte légal."
    assert records[1].path == records[0].path  # it sits where its neighbour does, whatever the site calls the place
    assert source.release.expected_sections == 6 and source.missing == []


def test_a_listed_section_we_could_not_read_counts_as_missing(monkeypatch, tmp_path):
    _edition(tmp_path, [_row(1)])
    site(monkeypatch, section(1), section(2, None), read=lambda shelf, s: None)
    source = OpenStateCodes(tmp_path, "WY")
    assert source.missing == ["2"] and source.release.expected_sections == 2


def test_a_changed_site_stops_the_load(monkeypatch, tmp_path):
    _edition(tmp_path, [_row(1)])
    site(monkeypatch, section(1), listed=100)
    with pytest.raises(ValueError, match="layout may have changed"):
        OpenStateCodes(tmp_path, "WY")


def test_each_section_is_credited_to_the_source_it_came_from(monkeypatch, tmp_path, conn):  # noqa: F811
    _edition(tmp_path, [_row(1), _row(3)])
    site(monkeypatch, section(1), section(2), section(3))

    def rows():
        return conn.execute("""SELECT c.citation, s.id, s.is_official, v.effective_date = s.retrieved_on FROM statute_version v
            JOIN code_node c ON c.id = v.code_node_id JOIN law_source s ON s.id = v.source_id
            WHERE c.source_identifier LIKE 'WY:%' ORDER BY c.sort_order""").fetchall()

    source = OpenStateCodes(tmp_path, "WY")
    result = load(conn, source.release, source.records())
    main = source.release.source.id
    want = [("Wyo. Stat. § 1", main, False, True), ("Wyo. Stat. § 2", "wy-statutes-official", True, True), ("Wyo. Stat. § 3", main, False, True)]
    assert result.sections == 3 and rows() == want
    again = OpenStateCodes(tmp_path, "WY")
    counts = load(conn, again.release, again.records()).counts
    assert counts["versions_new"] == counts["nodes_new"] == 0 and rows() == want


@pytest.mark.parametrize("name, gone", [
    ("Repealed", True), ("9-30-6, 9-30-7. Repealed by SL 1978", True), ("— 1-1-5. Repealed", True), ("to 2-9-24. Transferred to § 3", True),
    ("Reserved parking", False), ("Tortious acts", False), ("911 emergency calls", False), ("Definitions. [Repealed effective January 1, 2028.]", False),
])
def test_a_name_that_stands_for_no_law(name, gone):
    assert ss._gone(name) == gone


@pytest.mark.parametrize("file, number", [
    ("HRS_0431-0010C-0104.htm", "431:10C-104"), ("HRS_0011-0001_0005.htm", "11-1.5"), ("HRS_0291E-0061.htm", "291E-61"),
])
def test_hawaii_numbers_come_from_the_file_names(file, number):
    assert ss.hawaii_number(file) == number


def test_south_dakota_lists_a_section_once_and_not_the_ones_it_only_mentions(tmp_path):
    link = '<a href="https://sdlegislature.gov/Statutes?Statute={0}">{0}</a>'
    pages = {
        "Title": [{"Statute": "15", "CatchLine": "CIVIL PROCEDURE"}],
        "Statute/15": {"Html": 'Statute=15-6"'},
        "Statute/15-6": {"CatchLine": "RULES", "Html": f"""<body><p>{link.format("15-6-4(a)")} Summons--Form.</p><p>{link.format("15-6-5")} Transferred to § {link.format("15-6-9")}.</p>
            <p>{link.format("15-6-4(a)")}. Summons--Form. The summons shall be readable.</p><p>See {link.format("15-6-8")}.</p></body>"""},
    }

    def fetch(url):
        file = tmp_path / "page"
        file.write_text(json.dumps(pages[url.partition("/api/Statutes/")[2]]))
        return Path(file)

    assert [(s.number, s.name) for s in ss.south_dakota(Shelf(fetch))] == [("15-6-4(a)", "Summons--Form"), ("15-6-5", "Transferred to § 15-6-9")]


def test_nebraska_reads_a_section_without_its_source_note(tmp_path):
    (tmp_path / "s").write_text("""<html><body><div class='statute'><h2>1-101.</h2><h3>Dogs; leash; required.</h3>
      <p>(1) A dog must be on a leash.</p><p>(2) At home it need not be.</p><div><h2>Source</h2><ul><li>Laws 1990, LB 1.</li></ul></div></div></body></html>""")
    s = ss.Section("1-101", "", "https://ne.test/1-101", TITLE)
    ss.nebraska_section(Shelf(lambda url: tmp_path / "s"), s)
    assert s.name == "Dogs; leash; required"
    assert s.text.startswith("(1) A dog must be on a leash.\n(2) At home it need not be.")


@pytest.mark.parametrize("style", ["lm_5f_stat", "p_pt", "P1"])
def test_kansas_reads_the_law_whatever_its_style_and_stops_at_the_history(tmp_path, style):
    (tmp_path / "s").write_text(f"""<html><body><div class="statute-body"><div>PrevArticle 1.Next</div>
      <p class="{style}"><span class="stat_5f_number">1-101.</span> <span class="stat_5f_caption">Dogs; leash.</span> (a) A dog must be on a leash.</p>
      <p class="{style}">(b) At home it need not be.</p><p class="{style}">History: L. 1990, ch. 1, § 1; July 1.</p>
      <p class="{style}">CASE ANNOTATIONS</p><p class="{style}">1. A cat is not a dog.</p></div></body></html>""")
    s = ss.Section("1-101", "", "https://ks.test/1-101", TITLE)
    ss.kansas_section(Shelf(lambda url: tmp_path / "s"), s)
    assert (s.name, s.text) == ("Dogs; leash", "(a) A dog must be on a leash.\n(b) At home it need not be.")


@pytest.mark.parametrize(("page", "want"), [
    ("<p><b>&nbsp;§431:1-101.5</b>&nbsp;<b>Dogs;</b> <b>leash.</b> (a) A dog must be on a leash.</p><p class='XNotesHeading'>Note</p><p>Old.</p>", ("Dogs; leash", "(a) A dog must be on a leash.")),
    ("<p class='XNotes'><b>[§431:1-101.5] Dogs. </b>A dog must be on a leash. [L 1990, c 1, §1]</p>", ("Dogs", "A dog must be on a leash.")),
    ("<p>§<b>431:1‑101.5Dogs.</b> [Section effective until May 1.] A dog must be on a leash.</p>", ("Dogs", "[Section effective until May 1.] A dog must be on a leash.")),
    ("<p>§431:1-101.5  Dogs. A dog must be on a leash.</p>", ("Dogs", "A dog must be on a leash.")),
    ("<p><b>§431:1-101.5 REPEALED.</b> L 1990, c 1, §1.</p>", ("REPEALED", None)),
])
def test_hawaii_tells_the_number_the_heading_and_the_law_apart(tmp_path, page, want):
    (tmp_path / "s").write_text(f"<html><body>{page}</body></html>")
    s = ss.Section(ss.hawaii_number("HRS_0431-0001-0101_0005.htm"), "", "https://hi.test/x", TITLE)
    ss.hawaii_section(Shelf(lambda url: tmp_path / "s"), s)
    assert (s.number, s.name, s.text) == ("431:1-101.5", *want) and s.void == (want[1] is None)


def test_hawaii_numbers_add_up_from_the_files_name():
    assert [ss.hawaii_number(f"HRS_{x}.htm") for x in ("0235-0110_0009_0001", "0046-0015_0003", "0431-0010A-0116")] == ["235-110.91", "46-15.3", "431:10A-116"]


def test_kentucky_and_idaho_follow_the_parts_of_a_chapter(tmp_path):
    ky, idaho = "https://apps.legislature.ky.gov/law/statutes/", "https://legislature.idaho.gov/statutesrules/idstat/"
    link = "<table><tr><td><a class='statute' href='{}'>{}</a></td><td>Dogs</td></tr></table>".format
    pages = {
        ky: link("chapter.aspx?id=1", "Chapter titles are not the law. See KRS Chapter 304.") + link("chapter.aspx?id=1", "CHAPTER 304 INSURANCE CODE") + link("chapter.aspx?id=2", "Subtitle 39 Motor Vehicles") + link("chapter.aspx?id=3", "RULES OF EVIDENCE"),
        ky + "chapter.aspx?id=1": link("statute.aspx?id=1", ".001 Repealed, 1970"), ky + "chapter.aspx?id=2": link("statute.aspx?id=2", ".39-060 Leashes."),
        idaho: link("/statutesrules/idstat/Title28", "TITLE 28"), idaho + "Title28": link("/statutesrules/idstat/Title28/T28CH1", "CHAPTER 1"),
        idaho + "Title28/T28CH1": link("/statutesrules/idstat/Title28/T28CH1PT2", "PART 2.") + link("/statutesrules/idstat/Title28/T28CH1SCHI", "ARTICLE I"),
        idaho + "Title28/T28CH1SCHI": link("/statutesrules/idstat/Title28/T28CH1SCHI/SECT28-1-101", "28-1-101"),
        idaho + "Title28/T28CH1PT2": link("/statutesrules/idstat/Title28/T28CH1PT2/SECT28-1-201", "28-1-201"),
    }

    def fetch(url):
        (tmp_path / "s").write_text(f"<html><body>{pages[url]}</body></html>")
        return tmp_path / "s"

    assert [(s.number, s.name, [level.key for level in s.path]) for s in ss.kentucky(Shelf(fetch))][1:] == [("304.39-060", "Leashes", [Level("chapter", "304").key, Level("subtitle", "39").key])]
    assert [(s.number, s.path[-1].num) for s in ss.idaho(Shelf(fetch))] == [("28-1-201", "2"), ("28-1-101", "I")]


def test_north_dakota_shows_both_versions_of_a_section_that_is_due_to_change(monkeypatch):
    page = """1-02-01. Leash.
A dog must be on a leash.

1-02-02. (Effective through July 31, 2027) Cats - Penalty. A cat needs no leash.

1-02-02. (Effective after July 31, 2027) Cats - Penalty. A cat must be on a leash.

1-02-03. Birds. A bird needs no leash.
"""
    monkeypatch.setattr(ss, "layout", lambda _: page)
    path = (Level("title", "1", ""), Level("chapter", "1-02", ""))
    one, two = (ss.Section(n, "", "https://nd.test/c.pdf#x", path) for n in ("1-02-01", "1-02-02"))
    for s in (one, two):
        ss.north_dakota_section(Shelf(lambda url: Path(url)), s)
    assert (one.name, one.text) == ("Leash", "A dog must be on a leash.")
    assert "through July 31, 2027" in two.text and "A cat needs no leash." in two.text and "A cat must be on a leash." in two.text
    assert "bird" not in two.text


@pytest.mark.parametrize("number, catch, page, name, text, void", [
    ("15-6-6", "Time", "15-6-6. Time.", "Time", "", True),
    ("2-6-31", "2-6-31 to 2-6-34. Executed", "2-6-31 to 2-6-34. Executed.", "Executed", "", True),
    ("13-48-22", "13-48-22, 13-48-23. Unconstitutional", "13-48-22, 13-48-23. Unconstitutional.", "Unconstitutional", "", True),
    ("10-58-5", "10-58-5. Disposition of tax", "10-58-5. Disposition of tax. The tax must be deposited.", "Disposition of tax", "The tax must be deposited.", False),
])
def test_south_dakota_headings_and_spent_sections_are_not_law(tmp_path, number, catch, page, name, text, void):
    file = tmp_path / "page"
    file.write_text(json.dumps({"CatchLine": catch, "Html": f"<html><body><p>{page}</p><p>Source: SL 1990.</p></body></html>"}))
    s = ss.Section(number, "", "", ())
    ss.south_dakota_section(Shelf(lambda url: file), s)
    assert (s.name, s.text, s.void) == (name, text, void)
