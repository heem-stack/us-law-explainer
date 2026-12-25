"""State constitutions, on small pages shaped like the states' own."""

import pytest

from law_engine import coverage
from law_engine.cli import jobs_for
from law_engine.sources import state_constitutions
from law_engine.sources.constitution_text import Page, Site, one_html, problems, split
from law_engine.sources.state_constitutions import SITES, StateConstitution


def sections(text, **site):
    site = Site("Publisher", "https://example.gov", lambda get: [], **site)
    return split(site, [Page("https://example.gov/c", [line.strip() for line in text.strip().split("\n")])])


def test_a_table_of_contents_is_not_taken_for_the_law():
    found = sections(
        """ARTICLE I
        BILL OF RIGHTS
        Section 1. Inherent rights.
        Section 2. Freedom of speech.
        ARTICLE I
        BILL OF RIGHTS
        Section 1. Inherent rights.
        All people are born equally free.
        Section 2. Freedom of speech.
        Every person may freely speak.""",
        name_next=True,
    )
    assert [(s.article, s.article_name, s.number, s.heading, s.text) for s in found] == [
        ("I", "BILL OF RIGHTS", "1", "Inherent rights.", "All people are born equally free."),
        ("I", "BILL OF RIGHTS", "2", "Freedom of speech.", "Every person may freely speak."),
    ]


def test_editors_notes_and_page_heads_stay_out_and_cut_lines_are_joined():
    (one, two) = sections(
        """ARTICLE II
        LEGISLATURE
        Section 1. Where the power is vested.
        The legislative power is vested in a senate and a house of repre-
        sentatives.
        ARTICLE II
        Page 12
        They meet each year.
        History: Amended 1970.
        This note runs on.
        Section 2. Terms.
        Two years.""",
        name_next=True, wrapped=True, drop=r"Page \d+$", notes="History:",
    )
    assert one.text == "The legislative power is vested in a senate and a house of representatives.\nThey meet each year."
    assert two.text == "Two years."


def test_an_amendment_that_quotes_a_section_stays_whole():
    found = sections(
        """ARTICLE I
        Article I. The first text.
        Article VII. is hereby changed.
        Article II. The second text.""",
        heading=None, consecutive=True, article=r"ARTICLE (?P<num>[IVX]+)(?P<name>)$", section=r"Article (?P<num>[IVX]+)\.\s*(?P<rest>.*)$",
    )
    assert [s.text for s in found] == ["The first text.\nArticle VII. is hereby changed.", "The second text."]


def test_problems_names_skipped_and_repeated_numbers():
    found = sections("ARTICLE I\nSection 1. A.\nText.\nSection 3. B.\nText.\nSection 3. C.\nOther.")
    assert problems(found) == ["I 3 appears 2 times", "article I has no section 2"]


PAGE = """<html><body><h2>ARTICLE I</h2><p>BILL OF RIGHTS</p><h3>Section 1. Rights.</h3><p>All are free.</p>
<h3>Section 1. Rights.</h3><p>All will be freer from 2030.</p><h3>Section 2. Speech.</h3><p>All may speak.</p></body></html>"""


@pytest.fixture()
def ohio(monkeypatch, tmp_path):
    def fake(url, dest, **_):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(PAGE)

    monkeypatch.setattr(state_constitutions, "fetch", fake)
    monkeypatch.setattr(state_constitutions.time, "sleep", lambda _: None)

    def load(expected):
        monkeypatch.setitem(SITES, "OH", Site("Ohio", "https://example.gov", one_html("https://example.gov/c"), name_next=True, sections=expected))
        return StateConstitution(tmp_path, "OH")

    return load


def test_records_are_cited_as_lawyers_cite_them_and_two_versions_both_load(ohio):
    source = ohio(3)
    assert [r.citation for r in source.records()] == ["Ohio Const. art. I, § 1", "Ohio Const. art. I, § 1 [2]", "Ohio Const. art. I, § 2"]
    assert source.release.scope == "const:" and source.release.expected_sections == 3


def test_a_changed_page_stops_the_load(ohio):
    with pytest.raises(ValueError, match="page layout may have changed"):
        ohio(200)


def test_every_state_is_loaded_or_has_a_reason():
    for j in coverage.catalog():
        if j["kind"] == "state":
            assert j["code"] in SITES or j["constitution_gaps"], j["code"]
            assert j["constitution_url"].startswith("https://"), j["code"]
    assert all(site.sections for site in SITES.values())


def test_codes_name_their_jobs():
    assert jobs_for(["ca"]) == (["CA-statutes", "CA-constitution"], [])
    assert jobs_for(["US"])[0] == ["US-constitution", "US-statutes", "US-regulations"]
    assert jobs_for(["constitutions"])[0] == [f"{c}-constitution" for c in SITES]
    assert jobs_for(["AL-constitution", "TX-constitution"]) == (["TX-constitution"], ["AL-constitution"])
    assert set(jobs_for(["all"])[0]) >= {"US-statutes", "CA-statutes", "CA-constitution"}
