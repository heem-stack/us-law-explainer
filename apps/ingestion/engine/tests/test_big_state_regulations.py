"""Illinois, New Mexico and Texas, on small pages shaped like each state's own."""

import json

import pytest
from lxml import html

from law_engine import cli
from law_engine.model import Level
from law_engine.sources import big_state_regulations as big
from law_engine.sources.state_regulations import BOOKS, Shelf, StateRegulations

PATH = (Level("title", "1", "Dogs"),)


def illinois(section, body):
    above = "TITLE 77: PUBLIC HEALTH<br>CHAPTER I: DEPARTMENT OF DOGS<br>SUBCHAPTER a: LEASHES<br>PART 890 KENNEL CODE"
    page = f"<html><body><div class='heading'>{above}<br>SECTION {section}</div>{body}</body></html>"
    shelf = Shelf(fetch=pytest.fail)
    return shelf, list(big.illinois_section(shelf, html.fromstring(page), "https://il.test/R.html"))


def test_illinois_reads_the_rule_and_where_it_sits():
    shelf, (rule,) = illinois("890.110 LEASHES", "<p><b>Section 890.110&nbsp; Leashes</b></p><p>A dog must be on a leash, as Section 890.120 says.</p>")
    assert (rule.number, rule.heading) == ("77 Ill. Adm. Code 890.110", "Leashes")
    assert rule.text == "A dog must be on a leash, as Section 890.120 says."
    assert [(level.kind, level.num) for level in rule.path] == [("title", "77"), ("chapter", "I"), ("subchapter", "a"), ("part", "890")]


def test_an_illinois_table_keeps_its_rows():
    _, (rule,) = illinois("890.TABLE A LEASHES", "<table><tr><td>Dog</td><td>Feet</td></tr><tr><td><p>Small</p></td><td></td><td>6</td></tr></table>")
    assert (rule.number, rule.text) == ("77 Ill. Adm. Code 890.Table A", "Dog | Feet\nSmall | 6")


def test_an_illustration_under_an_illinois_appendix_has_its_own_number():
    label, top = "890.APPENDIX B ILLUSTRATIONS FOR SUBPART A", "<p>Section 890.APPENDIX B Illustrations for Subpart A</p>"
    _, (rule,) = illinois(label, top + "<p>Section 890.ILLUSTRATION C Knots</p><p>Tie it twice.</p>")
    assert (rule.number, rule.heading, rule.text) == ("77 Ill. Adm. Code 890.Appendix B.Illustration C", "Knots", "Tie it twice.")
    shelf, none = illinois(label, top + "<p>Section 890.ILLUSTRATION T Bows (Repealed)</p><p>(Source: Repealed at 28 Ill. Reg. 4215)</p>")
    assert not none and shelf.gone == {"77 Ill. Adm. Code 890.Appendix B.Illustration T"}
    shelf, none = illinois(label, top + "<p>Section 890.ILLUSTRATION D Bows</p><p>(Referenced in Section 890.110)</p><p>(Source: Amended at 38 Ill. Reg. 9940)</p>")
    assert not none and not shelf.gone and shelf.unread  # only a drawing


def test_new_mexico_tells_a_rule_from_a_citation_and_stops_at_the_history():
    lines = ["TITLE 1 DOGS", "1.2.3.1 ISSUING AGENCY: Dog Board.", "[1.2.3.1 NMAC - N, 1/1/2001]", "1.2.3.2 SCOPE: All dogs, as in", "1.2.3.1 NMAC and others.",
             "1.2.3.3 - 1.2.3.7 [RESERVED]", "1.2.3.8 LEASHES:", "A. Six feet.", "HISTORY OF 1.2.3 NMAC:", "Pre-NMAC History: none."]
    shelf = Shelf(fetch=pytest.fail)
    found = [(r.number, r.heading, r.text) for r in big.new_mexico_part(shelf, lines, "1.2.3", PATH, "https://nm.test/1")]
    assert found == [("1.2.3.1", "Issuing Agency", "Dog Board."), ("1.2.3.2", "Scope", "All dogs, as in\n1.2.3.1 NMAC and others."), ("1.2.3.8", "Leashes", "A. Six feet.")]


def test_texas_follows_its_viewer_down_to_each_rule(tmp_path):
    def words(*items):
        return {"ui": [{"#v": x} if isinstance(x, str) else x for x in items]}

    pages = {
        "VIEW_TAC": words("TITLE 1", "ADMINISTRATION"),
        "VIEW_TAC&title=1": words("TITLE 1", "ADMINISTRATION", "CHAPTER 52", "LEASHES"),
        "VIEW_TAC&title=1&chapter=52": words("CHAPTER 52", "LEASHES", "§52.1", {"#t": "SafeLink", "uri": "/x?recordId=7"}, "Leashes"),
        "VIEW_TAC_SUMMARY&recordId=7": words("§52.1", {"richText": "<p>A dog must be on a leash.</p><p>Source Note: new.</p>"}),
    }

    def fetch(url):
        file = tmp_path / "page"
        file.write_text(json.dumps(pages[url.partition("interface=")[2]]))
        return file

    shelf = Shelf(fetch=fetch)
    (rule,) = big.texas(shelf)
    assert (rule.number, rule.heading, rule.text) == ("1 Tex. Admin. Code § 52.1", "Leashes", "A dog must be on a leash.")
    assert [(level.kind, level.num, level.name) for level in rule.path] == [("title", "1", "Administration"), ("chapter", "52", "Leashes")]
    assert shelf.listed == {rule.number}


def test_the_pages_of_a_slow_state_can_be_collected_without_a_database(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(StateRegulations, "__init__", lambda self, root, code: vars(self).update(found=[1, 2], missing=[3]))
    assert cli.main(["collect", "IL-regulations", "--data", str(tmp_path)]) == 0
    assert "2 sections read, 1 listed" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.main(["collect", "IL-statutes"])
    assert BOOKS["IL"].pause == 10  # seconds, as the state asks
